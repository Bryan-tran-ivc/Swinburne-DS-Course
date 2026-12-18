/**
 * PlotlyChart.jsx - the one base component every chart wrapper is built on.
 *
 * Why a base component:
 *  - Plotly is about 3.5 MB. It is loaded with a dynamic import() the first time a
 *    chart is shown, so Vite puts it in its own file and the first page paint does not
 *    wait for it. While it loads, a skeleton is shown.
 *  - Fonts, colours, margins, legend position and the toolbar are set once here, so
 *    all charts look the same and come from the design tokens.
 *  - The same mounted chart supports inspection in full screen, point selection,
 *    zoom and PNG export.
 *
 * Wrappers (LineChart, BarChart, ...) only build `data` and `layout` for it.
 */
import { Component, lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import Button from '../Button.jsx'
import EmptyState from '../EmptyState.jsx'
import ErrorState from '../ErrorState.jsx'
import Skeleton from '../Skeleton.jsx'
import { baseAxis, chartLayout, useChartColors } from './chartTheme.js'
import './chartFrame.css'

/** Cached promise so Plotly is downloaded once, even if many charts mount together. */
let plotlyPromise = null

/**
 * Load Plotly and build the React component bound to it.
 * @returns {Promise<{Plotly: object, Plot: import('react').ComponentType<any>}>}
 */
function loadPlotly() {
  if (!plotlyPromise) {
    plotlyPromise = Promise.all([import('plotly.js-dist-min'), import('react-plotly.js/factory')])
      .then(([plotlyModule, factoryModule]) => {
        const Plotly = plotlyModule.default || plotlyModule
        return { Plotly, Plot: factoryModule.default(Plotly) }
      })
      .catch((error) => {
        plotlyPromise = null // allow a retry after a network failure
        throw error
      })
  }
  return plotlyPromise
}

/** React.lazy wrapper: renders nothing until the Plotly chunk has arrived. */
function createLazyPlot() {
  return lazy(() => loadPlotly().then(modules => ({ default: modules.Plot })))
}
const DefaultPlot = createLazyPlot()

/**
 * Catches a failed Plotly download (for example offline) so one chart cannot blank the page.
 * Error boundaries must be class components; this is the only class in the project.
 */
class ChartBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { failed: false }
  }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (this.state.failed) {
      return (
        <ErrorState
          title="The chart could not be loaded"
          error={{ message: 'The chart library failed to load. Check your connection and try again.' }}
          onRetry={() => { this.props.onRetry(); this.setState({ failed: false }) }}
        />
      )
    }
    return this.props.children
  }
}

/**
 * Combine the shared base layout with a wrapper's layout. Axes are merged one level deep
 * so a wrapper can add a title without losing the base grid colours.
 * @param {object} base
 * @param {object} extra
 * @returns {object}
 */
function mergeLayout(base, extra) {
  const merged = { ...base, ...extra }
  for (const key of ['xaxis', 'yaxis', 'legend', 'margin', 'font']) {
    if (base[key] || extra[key]) merged[key] = { ...base[key], ...extra[key] }
  }
  return merged
}

/**
 * Turn {value, label, color, dash} descriptions into Plotly shapes + annotations.
 * @param {Array<{value: number, label?: string, color?: string, dash?: string}>} lines
 * @param {'v'|'h'} direction - 'v' vertical line at x=value, 'h' horizontal line at y=value
 * @param {{ink: string, panel: string}} colors
 * @returns {{shapes: object[], annotations: object[]}}
 */
function referenceLines(lines, direction, colors) {
  const shapes = []
  const annotations = []
  for (const line of lines || []) {
    const color = line.color || colors.ink
    const vertical = direction === 'v'
    shapes.push({
      type: 'line',
      xref: vertical ? 'x' : 'paper',
      yref: vertical ? 'paper' : 'y',
      x0: vertical ? line.value : 0,
      x1: vertical ? line.value : 1,
      y0: vertical ? 0 : line.value,
      y1: vertical ? 1 : line.value,
      line: { color, width: 2, dash: line.dash || 'dash' },
    })
    if (line.label) {
      annotations.push({
        xref: vertical ? 'x' : 'paper',
        yref: vertical ? 'paper' : 'y',
        x: vertical ? line.value : 1,
        y: vertical ? 1 : line.value,
        text: line.label,
        showarrow: false,
        xanchor: vertical ? 'left' : 'right',
        yanchor: vertical ? 'top' : 'bottom',
        font: { color, size: 12 },
        bgcolor: colors.panel,
      })
    }
  }
  return { shapes, annotations }
}

/**
 * @param {object} props
 * @param {object[]} props.data - Plotly traces built by a wrapper
 * @param {object} [props.layout] - Plotly layout from the wrapper (axis titles, barmode, ...)
 * @param {string} props.ariaLabel - one sentence describing the chart for screen readers
 * @param {number} [props.height=360] - chart height in pixels
 * @param {boolean} [props.loading=false] - show a skeleton instead of the chart
 * @param {boolean} [props.isEmpty=false] - show an empty state instead of the chart
 * @param {string} [props.emptyMessage='There is no data to chart yet.']
 * @param {string} [props.fileName='fraudlens-chart'] - name of the downloaded PNG (without extension)
 * @param {boolean} [props.showDownload=true] - show the "Download PNG" button
 * @param {(point: {x: *, y: *, z?: *, pointIndex: number, curveNumber: number, seriesName?: string, customdata?: *}) => void} [props.onPointClick]
 *        called when the user clicks a point, bar or cell
 * @param {(update: object) => void} [props.onRelayout] - called after zoom/pan with Plotly's update object (see getXRange)
 * @param {Array<{value: number, label?: string, color?: string, dash?: string}>} [props.verticalLines] - reference lines at x values (e.g. the threshold)
 * @param {Array<{value: number, label?: string, color?: string, dash?: string}>} [props.horizontalLines] - reference lines at y values
 * @returns {JSX.Element}
 */
export default function PlotlyChart({
  data,
  layout = {},
  ariaLabel,
  height = 360,
  loading = false,
  isEmpty = false,
  emptyMessage = 'There is no data to chart yet.',
  fileName = 'fraudlens-chart',
  showDownload = true,
  onPointClick,
  onSelectPoints,
  onRestyle,
  onRelayout,
  verticalLines,
  horizontalLines,
}) {
  const [LazyPlot, setPlot] = useState(() => DefaultPlot)
  const graphRef = useRef(null)
  const frameRef = useRef(null)
  const [downloading, setDownloading] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [actionError, setActionError] = useState('')

  useEffect(() => {
    function syncFullscreen() {
      setExpanded(Boolean(frameRef.current && document.fullscreenElement === frameRef.current))
    }
    document.addEventListener('fullscreenchange', syncFullscreen)
    return () => document.removeEventListener('fullscreenchange', syncFullscreen)
  }, [])

  async function toggleExpanded() {
    setActionError('')
    try {
      if (document.fullscreenElement === frameRef.current) await document.exitFullscreen()
      else await frameRef.current.requestFullscreen()
    } catch {
      setActionError('Your browser could not switch the chart view.')
    }
  }

  // Build the final layout only when inputs change (Plotly re-draws when layout changes).
  const colors = useChartColors()
  const finalLayout = useMemo(() => {
    const v = referenceLines(verticalLines, 'v', colors)
    const h = referenceLines(horizontalLines, 'h', colors)
    const base = chartLayout(colors, height)
    const merged = mergeLayout(base, layout)
    // Let Plotly size both axes to the available screen, including after rotation.
    if (expanded) {
      delete merged.width
      delete merged.height
    }
    // Re-apply base axis styling beneath whatever the wrapper set.
    merged.xaxis = { ...baseAxis(colors), ...layout.xaxis }
    merged.yaxis = { ...baseAxis(colors), ...layout.yaxis }
    merged.shapes = [...(layout.shapes || []), ...v.shapes, ...h.shapes]
    merged.annotations = [...(layout.annotations || []), ...v.annotations, ...h.annotations]
    return merged
  }, [colors, layout, height, verticalLines, horizontalLines, expanded])

  const config = useMemo(
    () => ({
      responsive: true,
      displaylogo: false,
      displayModeBar: 'hover',
      // The built-in camera button is replaced by our own labelled "Download PNG" button
      // because the toolbar only appears on hover and cannot be reached by keyboard.
      modeBarButtonsToRemove: ['toImage', 'sendDataToCloud', 'autoScale2d', ...(onSelectPoints ? [] : ['lasso2d', 'select2d'])],
    }),
    [onSelectPoints],
  )

  /** Handle a click on the plot: report the first clicked point in a simple shape. */
  function handleClick(event) {
    const point = event && event.points && event.points[0]
    if (!point || !onPointClick) return
    onPointClick({
      x: point.x,
      y: point.y,
      z: point.z,
      pointIndex: point.pointIndex,
      curveNumber: point.curveNumber,
      seriesName: point.data && point.data.name,
      customdata: point.customdata,
    })
  }

  /** Save the chart as a PNG using Plotly's own exporter. */
  async function handleDownload() {
    if (!graphRef.current) return
    setActionError('')
    setDownloading(true)
    try {
      const { Plotly } = await loadPlotly()
      await Plotly.downloadImage(graphRef.current, { format: 'png', filename: fileName, scale: 2 })
    } catch {
      setActionError('The PNG could not be downloaded. Try again.')
    } finally {
      setDownloading(false)
    }
  }

  if (isEmpty && !loading) {
    return <EmptyState icon="models" title="Nothing to chart yet" message={emptyMessage} />
  }

  return (
    <div className="chart" ref={frameRef} style={{ minHeight: expanded ? 0 : height }}>
      {loading ? (
        <Skeleton height={`${height}px`} />
      ) : (
        <>
          {expanded && <p className="chart__expanded-caption">{ariaLabel}</p>}
          <ChartBoundary onRetry={() => setPlot(() => createLazyPlot())}>
            <Suspense fallback={<Skeleton height={`${height}px`} />}>
              <div className="chart__plot" role="group" aria-label={ariaLabel}>
                <LazyPlot
                  onInitialized={(_, graph) => { graphRef.current = graph }}
                  onPurge={() => { graphRef.current = null }}
                  data={data}
                  layout={finalLayout}
                  config={config}
                  useResizeHandler
                  style={{ width: '100%', height: expanded ? '100%' : height }}
                  onClick={handleClick}
                  onSelected={onSelectPoints}
                  onRestyle={onRestyle ? update => onRestyle(update, graphRef.current) : undefined}
                  onRelayout={onRelayout}
                />
              </div>
            </Suspense>
          </ChartBoundary>
          {(document.fullscreenEnabled || showDownload) && (
            <div className="chart__toolbar">
              {document.fullscreenEnabled && (
                <Button size="sm" variant="ghost" onClick={toggleExpanded} aria-expanded={expanded}>
                  {expanded ? 'Exit expanded view' : 'Expand chart'}
                </Button>
              )}
              {showDownload && (
                <Button size="sm" variant="ghost" icon="download" onClick={handleDownload} loading={downloading}>
                  Download PNG
                </Button>
              )}
            </div>
          )}
          {actionError && <p className="chart__action-error" role="status">{actionError}</p>}
        </>
      )}
    </div>
  )
}
