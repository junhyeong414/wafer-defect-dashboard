import createPlotlyComponent from 'react-plotly.js/factory'
import Plotly from 'plotly.js/lib/core'
import bar from 'plotly.js/lib/bar'
import scattergl from 'plotly.js/lib/scattergl'

// Core includes scatter. These are the only other traces used by WaferIQ.
Plotly.register([bar, scattergl])
export default createPlotlyComponent(Plotly)
