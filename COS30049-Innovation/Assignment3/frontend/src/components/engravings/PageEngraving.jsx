import { CheckScene, MonitorScene, OverviewScene, QueueScene } from './PaymentScenes.jsx'
import { AccountScene, GuideScene, MissingScene, ModelsScene, StyleScene, TeamScene, ThresholdScene } from './ToolScenes.jsx'

const scenes = {
  overview: OverviewScene,
  check: CheckScene,
  monitor: MonitorScene,
  queue: QueueScene,
  thresholds: ThresholdScene,
  models: ModelsScene,
  account: AccountScene,
  guide: GuideScene,
  missing: MissingScene,
  style: StyleScene,
  team: TeamScene,
}

export default function PageEngraving({ scene }) {
  const Scene = scenes[scene]
  return (
    <svg className="page-engraving" viewBox="0 0 300 200" width="300" height="200"
      aria-hidden="true" focusable="false" fill="none" stroke="var(--color-ink-soft)"
      strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="150" cy="100" r="83" stroke="var(--color-border-strong)" strokeWidth="1" strokeDasharray="1 4" />
      <Scene />
    </svg>
  )
}
