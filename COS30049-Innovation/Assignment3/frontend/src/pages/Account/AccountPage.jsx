/**
 * Personal workspace preferences and password settings.
 */
import { useState } from 'react'
import { changePassword } from '../../api/auth.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import { useWorkspacePreferences } from '../../preferences/WorkspacePreferences.jsx'
import Button from '../../components/Button.jsx'
import Icon from '../../components/Icon.jsx'
import PageHeader from '../../components/PageHeader.jsx'
import Panel from '../../components/Panel.jsx'
import TextField from '../../components/TextField.jsx'
import { useToast } from '../../components/Toast.jsx'
import { fieldErrors } from './fieldErrors.js'
import './account.css'

const themeOptions = [
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]
const navigationOptions = [
  { value: 'top', label: 'Top bar' },
  { value: 'sidebar', label: 'Sidebar' },
]

function PreferenceChoice({ label, name, options, selected, onSelect }) {
  return (
    <fieldset className="preference-choice">
      <legend>{label}</legend>
      <div className="preference-choice__options">
        {options.map((option) => (
          <label key={option.value}>
            <input type="radio" name={name} value={option.value} checked={selected === option.value}
              onChange={() => onSelect(option.value)} />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function PreferencesPanel() {
  const { theme, navigation, setTheme, setNavigation, saveFailed, density, setDensity, pins, setPins, remember, setRemember } = useWorkspacePreferences()
  return (
    <Panel title="Workspace preferences" subtitle={saveFailed ? undefined : 'Changes are saved automatically for your account in this browser.'}>
      <div className="account-preferences">
        <PreferenceChoice label="Color theme" name="workspace-theme" options={themeOptions} selected={theme} onSelect={setTheme} />
        <PreferenceChoice label="Table density" name="density" options={[{value:'comfortable',label:'Comfortable'},{value:'compact',label:'Compact'}]} selected={density} onSelect={setDensity} />
        <PreferenceChoice label="Pin charts on Overview" name="pins" options={[{value:'none',label:'None'},{value:'bands',label:'Score bands'},{value:'activity',label:'Activity'},{value:'both',label:'Both'}]} selected={pins} onSelect={setPins} />
        <PreferenceChoice label="Remember queue filters" name="remember" options={[{value:'off',label:'Off'},{value:'on',label:'On'}]} selected={remember} onSelect={setRemember} />
        <PreferenceChoice label="Navigation position" name="workspace-navigation" options={navigationOptions} selected={navigation} onSelect={setNavigation} />
      </div>
      {saveFailed && <p className="preferences-warning" role="status">Your changes apply for this visit. Your browser could not save them for next time.</p>}
    </Panel>
  )
}

/**
 * The signed-in user's own password.
 * @returns {JSX.Element}
 */
function PasswordPanel() {
  const toast = useToast()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  const [saving, setSaving] = useState(false)
  const [errors, setErrors] = useState({ byField: {}, message: null })

  async function handleSubmit(event) {
    event.preventDefault()
    const byField = {}
    const length = Array.from(next).length
    if (!current) byField.current_password = 'Enter your current password.'
    if (length < 15 || length > 128) byField.new_password = 'Use 15 to 128 characters for your new password.'
    if (!repeat) byField.repeat = 'Enter your new password again.'
    else if (next !== repeat) byField.repeat = 'The two new passwords are different.'
    if (Object.keys(byField).length) {
      setErrors({ byField, message: null })
      const first = byField.current_password ? 'current-password' : byField.new_password ? 'new-password' : 'repeat-password'
      requestAnimationFrame(() => document.getElementById(first)?.focus())
      return
    }
    setSaving(true)
    setErrors({ byField: {}, message: null })
    try {
      await changePassword(current, next)
      setCurrent('')
      setNext('')
      setRepeat('')
      toast.success('Password changed. Your other browsers have been signed out.')
    } catch (error) {
      setErrors(fieldErrors(error))
    }
    setSaving(false)
  }

  return (
    <Panel title="Change your password" subtitle="15 to 128 characters. A few unrelated words make a strong password that is easy to remember. Your other signed-in browsers will be signed out.">
      <form className="stack account-form" onSubmit={handleSubmit} noValidate>
        <TextField
          id="current-password"
          label="Current password"
          type="password"
          value={current}
          onChange={setCurrent}
          autoComplete="current-password"
          error={errors.byField.current_password}
          required
        />
        <TextField
          id="new-password"
          label="New password"
          type="password"
          value={next}
          onChange={setNext}
          autoComplete="new-password"
          error={errors.byField.new_password}
          required
        />
        <TextField
          id="repeat-password"
          label="New password again"
          type="password"
          value={repeat}
          onChange={setRepeat}
          autoComplete="new-password"
          error={errors.byField.repeat}
          required
        />
        {errors.message && (
          <p className="field__message field__message--error" role="alert">
            <Icon name="error" size={16} />
            <span>{errors.message}</span>
          </p>
        )}
        <div className="row">
          <Button type="submit" variant="primary" loading={saving}>
            Change password
          </Button>
        </div>
      </form>
    </Panel>
  )
}

/**
 * @returns {JSX.Element}
 */
export default function AccountPage() {
  const { user } = useAuth()
  const isAdmin = user.role === 'admin'
  return (
    <div className="page">
      <PageHeader
        title="Settings"
        description={`Signed in as ${user.display_name} (${user.username}), ${isAdmin ? 'administrator' : 'analyst'}.`}
      />
      <div className="settings-layout">
        <PreferencesPanel />
        <PasswordPanel />
      </div>
    </div>
  )
}
