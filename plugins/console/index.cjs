// A DSH tool provider. The console retains authority over every operation.
const { readFileSync } = require('node:fs');

module.exports = {
  name: 'mimico-console',
  inject: ['tools'],
  apply(ctx) {
    const endpoint = new URL('/tools', process.env.MIMICO_GATEWAY);
    const tools = JSON.parse(readFileSync(process.env.MIMICO_TOOL_FILE, 'utf8'));
    for (const { name, description, parameters } of tools) {
      ctx.tools.register({
        name, description, parameters,
        output: {
          schema: { type: 'string' },
          render: (_args, text) => [{ type: 'text', text }],
        },
        async execute(args, { signal }) {
          const response = await fetch(endpoint, {
            method: 'POST',
            body: JSON.stringify({ name, args }),
            signal,
          });
          if (!response.ok) throw Error('Tool delivery interrupted. Check the result before repeating.');
          return response.text();
        },
      });
    }
  },
};
