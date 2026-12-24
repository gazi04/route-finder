"""The route map as a small Streamlit component that keeps the zoom between reruns.

``st.plotly_chart`` rebuilds the chart whenever its figure changes: the map blinks and loses its
zoom at every replay step. This component keeps one chart on the page and updates it in place with
``Plotly.react``; zoom and pan stay as long as the figure's ``uirevision`` stays the same.
"""

import plotly.graph_objects as go
import streamlit as st
from plotly.offline import get_plotlyjs
from streamlit.components.v2 import component

from kosovo_route_finder.viz import MAP_HEIGHT

#: Draws the figure, or updates it in place. No toolbar; the mouse wheel zooms.
_MAP_JS = """
// Streamlit may replace the component's container (seen when the "Inputs changed" note appears
// above the map), but this module is loaded once. So the chart is kept here and moved into the
// current container.
const chart = document.createElement("div");
let figure = null;
let shown = null;  // uirevision of the drawn figure

const draw = () => {
  if (!window.Plotly) { setTimeout(draw, 50); return; }  // load_plotly() is still on its way
  // Keep the user's zoom while uirevision stays the same. Plotly's own rule for this loses it
  // when the chart is moved and resized at once, so the ranges are carried over here.
  const { layout } = figure;
  const now = chart._fullLayout;
  if (now && shown === layout.uirevision) {
    for (const axis of ["xaxis", "yaxis"]) {
      if (now[axis].autorange === false) {
        Object.assign(layout[axis], { range: [...now[axis].range], autorange: false });
      }
    }
  }
  shown = layout.uirevision;
  // "autosize": a double click always shows the whole country again.
  const config = { displayModeBar: false, scrollZoom: true, doubleClick: "autosize" };
  window.Plotly.react(chart, figure.data, layout, config);
};

new ResizeObserver(() => {
  if (chart.isConnected && chart.layout) window.Plotly.Plots.resize(chart);
}).observe(chart);

export default function ({ data, parentElement }) {
  const container = parentElement.querySelector(".route-map");
  if (chart.parentElement !== container) container.replaceChildren(chart);
  figure = JSON.parse(data);
  draw();
}
"""


@st.cache_resource
def _plotly_script() -> str:
    """Plotly's own script from the installed package (offline); it sets ``window.Plotly``."""
    return get_plotlyjs() + "\nexport default function () {}\n"


def load_plotly() -> None:
    """Send Plotly's script (about 5 MB) to the page. Call it outside fragments, so that a
    fragment rerun doesn't send it again."""
    component("plotly_script", js=_plotly_script())(key="plotly_script")


def route_map(figure: go.Figure) -> None:
    """Show the figure from ``viz.build_map``, updating the map already on the page."""
    mount = component(
        "route_map", html='<div class="route-map"></div>', js=_MAP_JS, isolate_styles=False
    )
    mount(key="map", data=figure.to_json(), height=MAP_HEIGHT)
