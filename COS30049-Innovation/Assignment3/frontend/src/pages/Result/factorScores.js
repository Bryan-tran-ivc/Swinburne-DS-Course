// Each stored delta compares the saved score to one separately scored input swap.
export function factorEffect(factor) {
  return factor.direction === 'lowered' ? -Math.abs(factor.delta) : Math.abs(factor.delta)
}

export function scoreWithTypicalInput(score, factor) {
  return score - factorEffect(factor)
}
