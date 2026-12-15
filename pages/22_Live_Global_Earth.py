import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import datetime, timezone
from live_data import fetch_data

st.title("Live Global Earth")

st.caption(
    "Weather, ocean waves and atmospheric pollution"
)

mode = st.selectbox(
    "Scientific mode",
    ["weather", "marine", "air_quality"]
)

latitude = st.number_input(
    "Latitude",
    min_value=-90.0,
    max_value=90.0,
    value=12.97
)

longitude = st.number_input(
    "Longitude",
    min_value=-180.0,
    max_value=180.0,
    value=77.59
)

auto_refresh = st.checkbox(
    "Automatic refresh every 15 minutes",
    value=True
)

@st.cache_data(ttl=900, show_spinner=False)
def cached_data(mode, lat, lon):
    return fetch_data(mode, lat, lon)


@st.fragment(
    run_every="15m" if auto_refresh else None
)
def live_dashboard():

    if st.button("Refresh data now"):
        cached_data.clear()

    try:
        data = cached_data(
            mode, latitude, longitude
        )

        df = pd.DataFrame(data["hourly"])

        df["time"] = pd.to_datetime(
            df["time"], utc=True
        )

        variables = [
            c for c in df.columns
            if c != "time"
        ]

        variable = st.selectbox(
            "Scientific overlay",
            variables
        )

        now = pd.Timestamp.now(tz="UTC")

        past = df[df["time"] <= now]

        if past.empty:
            current = df.iloc[0]
        else:
            current = past.iloc[-1]

        value = current[variable]

        unit = data.get(
            "hourly_units", {}
        ).get(variable, "")

        if pd.notna(value):
            st.metric(
                variable.replace("_", " ").title(),
                f"{value:.2f} {unit}"
            )
        else:
            st.warning("Data unavailable")

        st.caption(
            f"Model valid time: {current['time']}"
        )

        st.caption(
            f"Page updated: "
            f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}"
        )

        locations = pd.DataFrame({
            "latitude": [latitude],
            "longitude": [longitude],
            "value": [value]
        })

        fig = px.scatter_geo(
            locations,
            lat="latitude",
            lon="longitude",
            hover_data=["value"],
            projection="orthographic"
        )

        fig.update_traces(
            marker=dict(
                size=14,
                color="orange"
            )
        )

        fig.update_geos(
            projection_rotation=dict(
                lat=latitude,
                lon=longitude
            ),
            showland=True,
            showocean=True
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        chart = px.line(
            df,
            x="time",
            y=variable,
            title=f"Hourly {variable}"
        )

        st.plotly_chart(
            chart,
            use_container_width=True
        )

        st.download_button(
            "Download scientific CSV",
            df.to_csv(index=False),
            file_name=f"{mode}.csv",
            mime="text/csv"
        )

        st.markdown(
            "Model data: [Open-Meteo]"
            "(https://open-meteo.com/)"
            " — [CC BY 4.0]"
            "(https://creativecommons.org/licenses/by/4.0/)."
            " Data selected and visualized."
        )

    except Exception as error:
        st.error(f"Data retrieval failed: {error}")


live_dashboard()
