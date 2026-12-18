// Invented transactions for the public walkthrough, independent of saved payments.
export const electronicsExample = {
  id: 'TX-1043', merchant: 'Electronics', amount: 486, time: '09:43', outcome: 'Confirmed fraud',
  clue: 'A new device made a third electronics charge in two minutes. The cardholder reported it as unauthorized.',
}

export const exampleTransactions = [
  { id: 'TX-1041', merchant: 'Metro fare', amount: 3.5, time: '08:12', outcome: 'Cleared',
    clue: 'The transit operator and morning fare match earlier trips on this card.' },
  { id: 'TX-1042', merchant: 'Corner market', amount: 32.8, time: '09:06', outcome: 'Cleared',
    clue: 'The cardholder recognized this purchase at their usual grocery store.' },
  electronicsExample,
  { id: 'TX-1044', merchant: 'Travel booking', amount: 219, time: '10:15', outcome: 'Under review',
    clue: 'A first payment to this travel merchant came from a new device. The analyst is awaiting confirmation.' },
  { id: 'TX-1045', merchant: 'Utility bill', amount: 64.2, time: '10:37', outcome: 'Cleared',
    clue: 'The payee and billing date match the monthly utility payment already on record.' },
]
