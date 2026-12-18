/**
 * FileDrop.jsx - choose a file by clicking a button or dropping it on the box.
 *
 * Built on a real <input type="file"> (visually hidden but focusable), so the keyboard
 * and screen readers work normally; drag and drop is an extra for mouse users.
 * It checks file extension and size on the client for a fast message; the server
 * still validates (413 for a file that is too large).
 */
import { useId, useRef, useState } from 'react'
import Icon from './Icon.jsx'

/**
 * Show a byte count as KB or MB.
 * @param {number} bytes
 * @returns {string}
 */
function sizeText(bytes) {
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`
}

/**
 * @param {object} props
 * @param {string} props.label - what to upload, e.g. "CSV file of payments"
 * @param {File|null} props.file - the currently chosen file (controlled by the parent)
 * @param {(file: File|null) => void} props.onFile - called with the accepted file, or null when cleared
 * @param {string} [props.accept='.csv'] - allowed extensions, comma separated
 * @param {number} [props.maxBytes] - largest allowed size in bytes (2 MB for batch upload)
 * @param {string} [props.help] - helper text
 * @param {string|null} [props.error] - message from the parent (for example a server error)
 * @returns {JSX.Element}
 */
export default function FileDrop({ label, file, onFile, accept = '.csv', maxBytes, help, error }) {
  const inputId = useId()
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [localError, setLocalError] = useState(null)

  /** Check a candidate file and pass it up if it is acceptable. */
  function take(candidate) {
    if (!candidate) return
    const allowed = accept.split(',').map((ext) => ext.trim().toLowerCase())
    const name = candidate.name.toLowerCase()
    if (!allowed.some((ext) => name.endsWith(ext))) {
      setLocalError(`Choose a ${allowed.join(' or ')} file.`)
      return
    }
    if (maxBytes && candidate.size > maxBytes) {
      setLocalError(`That file is ${sizeText(candidate.size)}. The limit is ${sizeText(maxBytes)}.`)
      return
    }
    setLocalError(null)
    onFile(candidate)
  }

  const message = localError || error
  return (
    <div className="field">
      <label htmlFor={inputId} className="field__label">
        {label}
      </label>
      <div
        className={`filedrop ${dragging ? 'filedrop--active' : ''}`.trim()}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          take(event.dataTransfer.files[0])
        }}
      >
        <Icon name="upload" size={28} />
        {file ? (
          <p className="filedrop__name">
            <strong>{file.name}</strong> ({sizeText(file.size)})
          </p>
        ) : (
          <p className="filedrop__hint">Drop a file here, or choose one.</p>
        )}
        <input
          id={inputId}
          ref={inputRef}
          className="filedrop__input"
          type="file"
          tabIndex={-1}
          accept={accept}
          aria-describedby={message ? `${inputId}-error` : help ? `${inputId}-help` : undefined}
          onChange={(event) => {
            take(event.target.files[0])
            // Reset so choosing the same file twice still triggers onChange.
            event.target.value = ''
          }}
        />
        <div className="row">
          <button type="button" className="btn btn--secondary btn--sm" onClick={() => inputRef.current && inputRef.current.click()}>
            Choose file
          </button>
          {file && (
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={() => {
                setLocalError(null)
                onFile(null)
              }}
            >
              Remove
            </button>
          )}
        </div>
      </div>
      {help && !message && (
        <p id={`${inputId}-help`} className="field__help">
          {help}
        </p>
      )}
      {message && (
        <p id={`${inputId}-error`} className="field__message field__message--error">
          <Icon name="error" size={16} />
          <span>{message}</span>
        </p>
      )}
    </div>
  )
}
