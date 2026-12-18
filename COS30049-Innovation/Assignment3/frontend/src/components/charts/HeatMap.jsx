/**
 * HeatMap.jsx - a grid of coloured cells with the value printed in each cell.
 * Used for "F1 by dataset and model". Clicking a cell calls `onPointClick` with x, y, z.
 *
 * The colour bar follows the current theme. Each cell also shows its numeric value.
 */
import { useMemo } from 'react'
import PlotlyChart from './PlotlyChart.jsx'
import { axisTitle, useChartColors } from './chartTheme.js'

/**
 * @param {object} props
 * @param {Array<Array<number|null>>} props.z - matrix of values: z[row][column], null for a missing cell
 * @param {string[]} props.x - column labels (left to right)
 * @param {string[]} props.y - row labels (top to bottom)
 * @param {string} props.xTitle - x axis title, e.g. "Model"
 * @param {string} props.yTitle - y axis title, e.g. "Dataset"
 * @param {string} [props.valueTitle='F1'] - title of the colour bar, with its unit if any
 * @param {number} [props.zmin] - value at the start of the colour scale
 * @param {number} [props.zmax] - value at the end of the colour scale
 * @param {string} [props.valueFormat='.2f'] - d3 number format for the text in each cell
 * @param {string} props.ariaLabel - one-sentence description for screen readers
 * @param {object} [props.chartProps] - any other PlotlyChart prop (onPointClick, height, loading, ...)
 * @returns {JSX.Element}
 */
export default function HeatMap({ z, x, y, xTitle, yTitle, valueTitle = 'F1', zmin, zmax, valueFormat = '.2f', ariaLabel, ...chartProps }) {
  const colors = useChartColors()
  const data = useMemo(() => {
    return [
      {
        type: 'heatmap',
        z,
        x,
        y,
        zmin,
        zmax,
        colorscale: [
          [0, colors.seqLow],
          [1, colors.seqHigh],
        ],
        xgap: 2,
        ygap: 2,
        hoverongaps: false,
        texttemplate: `%{z:${valueFormat}}`,
        colorbar: { title: { text: valueTitle, side: 'right' }, thickness: 14 },
        hovertemplate: `${xTitle}: %{x}<br>${yTitle}: %{y}<br>${valueTitle}: %{z:${valueFormat}}<extra></extra>`,
      },
    ]
  }, [colors, z, x, y, zmin, zmax, valueFormat, valueTitle, xTitle, yTitle])

  const layout = useMemo(
    () => ({
      xaxis: { title: { text: axisTitle(xTitle), standoff: 10 }, side: 'bottom', showgrid: false, tickangle: -30 },
      yaxis: { title: { text: axisTitle(yTitle), standoff: 10 }, autorange: 'reversed', showgrid: false },
      showlegend: false,
      dragmode: false,
    }),
    [xTitle, yTitle],
  )

  return (
    <PlotlyChart
      data={data}
      layout={layout}
      ariaLabel={ariaLabel}
      isEmpty={z.length === 0}
      fileName="fraudlens-heat-map"
      {...chartProps}
    />
  )
}
