import { promptTurns } from "./history.mjs";
// A single warm Qwen3 instance. Avoid spinning at cross-vCPU barriers on
// shared hosts; keep the common instruction prefix for llama.cpp KV reuse.
import {
  getLlama,
  LlamaCompletion,
  LlamaText,
  SpecialTokensText,
} from "node-llama-cpp";
import { createInterface } from "node:readline";

const llama = await getLlama({
  gpu: false,
  maxThreads: 1,
  build: "never",
  progressLogs: false,
});
const model = await llama.loadModel({ modelPath: process.argv[2] });
const context = await model.createContext({ contextSize: 11264, threads: 1 });
const sequence = context.getSequence();
const completion = new LlamaCompletion({ contextSequence: sequence });
const special = (s) => new SpecialTokensText(s);

function build(messages, tools, prefixOnly) {
  const turns = [];
  for (const { role, content } of promptTurns(messages, tools, prefixOnly)) {
    turns.push(
      special("<|im_start|>"),
      role + "\n" + content,
      special("<|im_end|>"),
      "\n",
    );
  }
  if (prefixOnly) return LlamaText(...turns).tokenize(model.tokenizer);
  return LlamaText(
    ...turns,
    special("<|im_start|>"),
    "assistant\n",
    special("<think>"),
    "\n\n",
    special("</think>"),
    "\n\n",
  ).tokenize(model.tokenizer);
}

function response(text, tools) {
  const answer = text.trim();
  if (
    answer.includes("</tool_call>") &&
    !answer.includes("<tool_call>") &&
    !answer.startsWith("{")
  )
    throw Error("Incomplete model action; nothing executed");
  if (!answer) throw Error("Local model returned no text");
  // Qwen GGUF tokenizers may consume </tool_call> as an end token.
  // Always require a complete single JSON object plus an explicit marker.
  if (!answer.startsWith("<tool_call>"))
    return { name: "answer", arguments: answer };
  const payload = answer
    .slice("<tool_call>".length)
    .replace(/<\/tool_call>$/, "")
    .trim();
  const call = JSON.parse(payload);
  if (!tools.some((t) => t.function.name === call.name))
    throw Error("Unknown local tool");
  const args =
    typeof call.arguments === "string"
      ? JSON.parse(call.arguments)
      : call.arguments;
  if (!args || typeof args !== "object" || Array.isArray(args))
    throw Error("Invalid tool arguments");
  return { name: call.name, arguments: JSON.stringify(args) };
}

for await (const line of createInterface({ input: process.stdin })) {
  try {
    const { messages, tools = [], prefixOnly = false } = JSON.parse(line);
    const tokens = build(messages, tools, prefixOnly);
    if (tokens.length > 10700)
      throw Error("Local context exceeds 10700 tokens");
    if (prefixOnly) {
      if (!sequence.nextTokenIndex) {
        await sequence.evaluateWithoutGeneratingNewTokens(tokens);
      }
      process.stdout.write(JSON.stringify({ primed: true }) + "\n");
      continue;
    }
    const res = await completion.generateCompletion(tokens, {
      temperature: 0,
      maxTokens: 256,
      contextShiftSize: 320,
      disableContextShift: true,
      signal: AbortSignal.timeout(420000),
    });
    const value = response(res, tools);
    process.stdout.write(
      JSON.stringify({
        value,
        prompt: tokens.length,
        completion: model.tokenize(res).length,
      }) + "\n",
    );
  } catch (e) {
    process.stdout.write(
      JSON.stringify({ error: String(e).slice(0, 240) }) + "\n",
    );
  }
}
