import { TEAM } from './team.js'
import Icon from '../../components/Icon.jsx'
import './team-cards.css'

export default function TeamRoster({ responsibilities = false }) {
  return <ul className={responsibilities ? 'team-cards team-cards--directory' : 'team-cards'} aria-label="Project team members">
    {TEAM.map(member => <li key={member.name}>
      <img src={member.photo} alt="" loading="lazy" style={{ objectPosition: member.position }} />
      <div className="team-cards__caption">
        <h3>{member.name}</h3>
        <p>{member.role}</p>
      </div>
      {responsibilities && <details>
        <summary>Responsibilities<span className="visually-hidden"> for {member.name}</span><Icon name="chevronDown" size={16} /></summary>
        <ul>{member.focus.map(item => <li key={item}>{item}</li>)}</ul>
      </details>}
    </li>)}
  </ul>
}
