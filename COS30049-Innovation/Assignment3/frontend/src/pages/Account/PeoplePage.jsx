import { Activity, useState } from 'react'
import { useAuth } from '../../auth/AuthContext.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Tabs from '../../components/Tabs.jsx'
import TeamRoster from '../Team/TeamRoster.jsx'
import AuditPanel from './AuditPanel.jsx'
import UsersPanel from './UsersPanel.jsx'
import './account.css'

const views = [{ id: 'team', label: 'Project team' }, { id: 'users', label: 'Workspace accounts' }, { id: 'audit', label: 'Security log' }]

export default function PeoplePage() {
  const { user } = useAuth()
  const [view, setView] = useState('team')
  const admin = user.role === 'admin'

  return <div className="page people-page">
    <PageHeader title="People" description={admin ? 'Meet the project team, manage workspace accounts or inspect the security log.' : 'Meet the FraudLens project team at the Ho Chi Minh City campus.'} />
    {admin ? <Tabs tabs={views} label="People views" value={view} onChange={setView}>
      {view === 'team' && <TeamRoster responsibilities />}
      <Activity mode={view === 'users' ? 'visible' : 'hidden'}><UsersPanel /></Activity>
      {view === 'audit' && <AuditPanel />}
    </Tabs> : <TeamRoster responsibilities />}
  </div>
}
