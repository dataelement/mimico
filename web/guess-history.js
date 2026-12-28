// Compare each move only with feedback the player could already see.
// A miss rules out a letter at that position, never at other positions.
export function guessHistory(length, attempts) {
  const found = Array(length).fill("");
  const misses = found.map(() => new Set());
  const rounds = attempts.map((row, index) => {
    const known = found.filter(Boolean).length;
    let kept = 0,
      retested = 0,
      discovered = 0;
    row.matches.forEach((hit, i) => {
      const letter = row.guess[i];
      if (hit) {
        if (found[i]) kept++;
        else discovered++;
        found[i] = letter;
      } else {
        if (misses[i].has(letter)) retested++;
        misses[i].add(letter);
      }
    });
    return {
      ...row,
      number: index + 1,
      unique: new Set(row.guess).size,
      known,
      kept,
      retested,
      discovered,
    };
  });
  return { found, rounds: rounds.reverse() };
}
