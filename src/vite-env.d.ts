/// <reference types="vite/client" />
declare module 'plotly.js/lib/core' {
  const core: { register(traces: object[]): void }
  export default core
}
declare module 'plotly.js/lib/bar'
declare module 'plotly.js/lib/scattergl'
