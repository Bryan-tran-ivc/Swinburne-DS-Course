export default function LensAvatar({ size = 'sm' }) {
  return <span className={`lens-avatar lens-avatar--${size}`} aria-hidden="true">
    <span className="brand-logo__mark"><i /></span>
  </span>
}
