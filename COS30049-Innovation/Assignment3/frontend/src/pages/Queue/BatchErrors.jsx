/**
 * BatchErrors.jsx - what the analyst sees when the server rejects a CSV: a clear
 * statement that NOTHING was scored, and a sortable table of every problem row.
 *
 * The server validates all rows before scoring any, so one bad row never leaves a
 * half-saved batch. It lists at most 200 problems; the message says when there are more.
 * "Download errors as CSV" lets the analyst fix the file in a spreadsheet next to the list.
 */
import Button from '../../components/Button.jsx'
import DataTable from '../../components/DataTable.jsx'
import Icon from '../../components/Icon.jsx'
import { downloadFile, toCsv } from '../../lib/csv.js'

/** Columns: row number (1 = first data row), field and message. All sortable. */
const COLUMNS = [
  { key: 'row', header: 'Row', align: 'right', sortable: true },
  { key: 'field', header: 'Field', sortable: true, render: (item) => item.field || '—' },
  { key: 'message', header: 'Problem', sortable: true },
]

/**
 * @param {object} props
 * @param {Array<{row: number, field?: string, message: string}>} props.rows - the problems
 * @param {string} props.message - the server's summary, for example "3 rows need attention."
 * @param {string} props.fileName - name of the uploaded file, for the downloaded errors file
 * @returns {JSX.Element}
 */
export default function BatchErrors({ rows, message, fileName }) {
  /** Save the problems as a CSV. */
  function download() {
    const base = fileName.replace(/\.csv$/i, '')
    downloadFile(toCsv(['row', 'field', 'message'], rows.map((r) => [r.row, r.field || '', r.message])), `${base}-errors.csv`)
  }
  return (
    <div className="stack">
      <div className="batch-banner" role="alert">
        <Icon name="error" size={20} />
        <div>
          <p className="batch-banner__title">Nothing was scored.</p>
          <p>{message.replace(/\s*Nothing was scored\.?/i, '')} Fix the rows below, then upload the file again. Row 1 is the first row under the header.</p>
        </div>
      </div>
      <DataTable
        caption="Rows in the file that need attention"
        columns={COLUMNS}
        rows={rows}
        rowKey={(item) => `${item.row}-${item.field}-${item.message}`}
      />
      <div className="row">
        <Button icon="download" onClick={download}>
          Download errors as CSV
        </Button>
      </div>
    </div>
  )
}
