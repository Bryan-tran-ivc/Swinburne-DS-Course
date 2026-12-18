import { useEffect, useRef } from 'react'
import { getPrediction, saveReview } from '../api/predictions.js'
import { useToast } from '../components/Toast.jsx'

export async function refreshContestedReview(id, update) {
  try {
    const { review } = await getPrediction(id)
    update(review)
    const note = review.note ? ' Their note: ' + review.note : ' They left no note.'
    return 'Another reviewer saved a decision. Compare the updated decision with your draft before saving.' + note
  } catch {
    return 'Another reviewer saved a decision. Your draft is still here. Reopen this case to load their update.'
  }
}

export function useReviewUndo() {
  const toast = useToast()
  const last = useRef(null)
  useEffect(() => () => toast.dismiss(last.current), [toast])
  return (id, previous, saved, update) => {
    toast.dismiss(last.current)
    last.current = toast.show('Review saved for result ' + id + '.', 'success', async () => {
      const restored = await saveReview(id, { status: previous.status, note: previous.note, expected: saved })
      update(restored.review)
      toast.success('Previous decision and note restored.')
    })
  }
}
