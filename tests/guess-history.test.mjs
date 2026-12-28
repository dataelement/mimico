import assert from "node:assert/strict";
import test from "node:test";
import { guessHistory } from "../web/guess-history.js";

test("a move only uses earlier feedback and keeps the public caption with its guess", () => {
  const first = { guess: "ALAN", matches: [true, false, false, false] };
  const moves = [
    first,
    {
      guess: "ELLA",
      matches: [false, false, false, true],
      strategy: "Try two Ls.",
    },
    { guess: "ANNA", matches: [true, true, true, true] },
  ];
  const { found, rounds } = guessHistory(4, moves);
  assert.deepEqual(found, [..."ANNA"]);
  assert.deepEqual(rounds[2], guessHistory(4, [first]).rounds[0]);
  assert.deepEqual(
    rounds.map(({ number, known, kept, discovered, retested }) => [
      number,
      known,
      kept,
      discovered,
      retested,
    ]),
    [
      [3, 2, 2, 2, 0],
      [2, 1, 0, 1, 1],
      [1, 0, 0, 1, 0],
    ],
  );
  assert.equal(rounds[2].unique, 3);
  assert.equal(rounds[1].strategy, "Try two Ls.");
  assert.equal(rounds[0].strategy, undefined);
  assert.equal(moves[0], first);
});

test("a miss at one position cannot rule out a letter elsewhere", () => {
  const { rounds } = guessHistory(2, [
    { guess: "AB", matches: [false, false] },
    { guess: "BA", matches: [false, false] },
    { guess: "AB", matches: [false, false] },
  ]);
  assert.deepEqual(
    rounds.map((r) => r.retested),
    [2, 0, 0],
  );
  assert.deepEqual(guessHistory(2, []), { found: ["", ""], rounds: [] });
});
