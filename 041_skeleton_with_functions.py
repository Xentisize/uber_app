import matplotlib.pyplot as plt
import pandas as pd
import pydeck as pdk
import seaborn as sns
import streamlit as st

# Set page config
st.set_page_config(
    page_title="Uber Analytics Dashboard", page_icon=":taxi:", layout="wide"
)


@st.cache_data
def load_data(path):
    # read the CSV file into a pandas dataframe
    df = pd.read_csv(path)
    return df


# make sure this file is in the same directory as this script
DATA_PATH = "./ncr_ride_bookings_with_coordinates.csv"

try:
    # load the data using the function
    uber_df = load_data(DATA_PATH)
except FileNotFoundError:
    st.error(f"Could not find {DATA_PATH}. Please check the filename.")
    st.stop()


st.markdown(
    """
    <div style="background-color:#0E1117;padding:15px;border-radius:10px">
    <h1 style="color:#FAFAFA;">Uber Ride Analytics Dashboard</h1>
    <p style="color:#CCCCCC;">Interactive Streamlit app for exploring Uber rides.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

menu = [
    "Overview",
    "Data Explorer",
    "Visualizations",
    "Geo Maps",
    "Filtered KPIs",
    "About",
]
choice = st.sidebar.selectbox("Navigation", menu)


# Function to show the overview
def show_overview(df):
    st.header("Overview")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total number of rides", len(df))

    if "Booking Value" in df.columns:
        with col2:
            st.metric("Average booking value (₹)", round(df["Booking Value"].mean(), 2))

    if "Ride Distance" in df.columns:
        with col3:
            st.metric("Average distance (miles)", round(df["Ride Distance"].mean(), 2))

    st.markdown("Use the menu on the left to explore data, charts, and maps.")


# Function to show the data explorer
def show_data_explorer(df):
    st.header("Data Explorer")

    with st.expander("Raw data (first 500 rows)"):
        st.dataframe(df.head(500))

    st.subheader("Select columns to view")
    cols = st.multiselect("Columns", df.columns.tolist(), default=df.columns.tolist())
    st.dataframe(df[cols].head(1000))

    st.subheader("Download selection")
    csv = df[cols].to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download as CSV",
        data=csv,
        file_name="uber_filtered.csv",
        mime="text/csv",
    )


# Function to show the visualizations
def show_visualizations(df):
    st.header("Visualizations")

    DATE_COL = "Date"

    if DATE_COL in df.columns:
        df[DATE_COL] = pd.to_datetime(df[DATE_COL], dayfirst=True, errors="coerce")
        rides_per_day = (
            df.set_index(DATE_COL).resample("D").size().rename("rides").to_frame()
        )
        st.subheader("Rides per day")
        st.line_chart(rides_per_day)

    # Example: rides by weekday
    if DATE_COL in df.columns:
        weekday_counts = (
            df[DATE_COL]
            .dt.day_name()
            .value_counts()
            .rename_axis("weekday")
            .to_frame("rides")
        )
        st.subheader("Rides by weekday")
        st.bar_chart(weekday_counts)

    # Example: correlation heatmap (as before)
    st.subheader("Correlation heatmap")
    num_df = df.select_dtypes(include=["int64", "float64"])
    if not num_df.empty:
        corr = num_df.corr(numeric_only=True)
        fig, ax = plt.subplots(figsize=(8, 6))
        sns.heatmap(corr, annot=True, cmap="Blues", fmt=".2f", ax=ax)
        st.pyplot(fig)


# Function to show the geospatial views
def show_geo_maps(df: pd.DataFrame):
    st.header("Geospatial views")

    PICKUP_LAT_COL = "Pickup Latitude"
    PICKUP_LON_COL = "Pickup Longitude"
    DROP_OFF_LAT_COL = "Dropoff Latitude"
    DROP_OFF_LON_COL = "Dropoff Longitude"

    map_type = st.radio("Choose map type", ["Pickups", "Dropoffs"])

    if map_type == "Pickups":
        selected_lat_col = PICKUP_LAT_COL
        selected_lon_col = PICKUP_LON_COL
        label = "pickup"
    else:
        selected_lat_col = DROP_OFF_LAT_COL
        selected_lon_col = DROP_OFF_LON_COL
        label = "dropoff"

    if {selected_lat_col, selected_lon_col}.issubset(df.columns):
        raw_coords = df[[selected_lat_col, selected_lon_col]].dropna().head(5000).copy()

        if raw_coords.empty:
            st.warning(
                f"No {label} coordinates available after dropping missing values."
            )
            return

        sample = raw_coords.rename(
            columns={selected_lat_col: "lat", selected_lon_col: "lon"}
        )

        center_lat = float(sample["lat"].mean())
        center_lon = float(sample["lon"].mean())

        point_color = [0, 180, 0] if label == "dropoff" else [200, 30, 0]
        sample["point_color"] = [point_color] * len(sample)

        layer = pdk.Layer(
            "ScatterplotLayer",
            data=sample,
            get_position="[lon, lat]",
            get_color="point_color",
            get_radius=80,
            radius_min_pixels=2,
            pickable=True,
        )

        view_state = pdk.ViewState(
            latitude=center_lat,
            longitude=center_lon,
            zoom=10,
            pitch=0,
        )

        deck = pdk.Deck(
            initial_view_state=view_state,
            layers=[layer],
        )

        st.write(f"Displaying {len(sample)} {label} locations")
        st.pydeck_chart(deck, use_container_width=True)

        st.subheader(f"Raw {label} coordinates used for plotting")
        st.dataframe(raw_coords, use_container_width=True)
    else:
        st.warning(f"{label.capitalize()} latitude/longitude columns not found.")


# Function to show the filtered KPIs
def show_filtered_kpis(df):
    st.header("Filtered KPIs")

    st.sidebar.subheader("Filters (KPIs)")

    DATE_COL = "Date"
    CITY_COL = "Pickup Location"

    # City filter
    if CITY_COL in df.columns:
        cities = ["All"] + sorted(df[CITY_COL].dropna().unique().tolist())
        selected_city = st.sidebar.selectbox("City", cities)
    else:
        selected_city = "All"

    # Date range filter
    if DATE_COL in df.columns:
        df[DATE_COL] = pd.to_datetime(df[DATE_COL], dayfirst=True, errors="coerce")
        valid_dates = df[DATE_COL].dropna()

        if valid_dates.empty:
            st.sidebar.warning("No valid dates available for filtering.")
            start_date = end_date = None
        else:
            min_date = valid_dates.min().date()
            max_date = valid_dates.max().date()
            selected_range = st.sidebar.date_input("Date range", [min_date, max_date])

            # Streamlit returns one date while range selection is incomplete.
            if isinstance(selected_range, tuple):
                selected_dates = list(selected_range)
                if len(selected_dates) == 2:
                    start_date, end_date = selected_dates
                elif len(selected_dates) == 1:
                    start_date = selected_dates[0]
                    end_date = None
                else:
                    start_date = end_date = None
            else:
                start_date = selected_range
                end_date = None
    else:
        start_date = end_date = None

    filtered = df.copy()

    if selected_city != "All" and CITY_COL in df.columns:
        filtered = filtered[filtered[CITY_COL] == selected_city]

    if start_date and end_date and DATE_COL in filtered.columns:
        mask = (filtered[DATE_COL].dt.date >= start_date) & (
            filtered[DATE_COL].dt.date <= end_date
        )
        filtered = filtered[mask]

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Filtered rides", len(filtered))

    if "fare_amount" in filtered.columns:
        with col2:
            st.metric("Avg fare", round(filtered["fare_amount"].mean(), 2))

    if "distance_km" in filtered.columns:
        with col3:
            st.metric("Avg distance (km)", round(filtered["distance_km"].mean(), 2))

    st.write("Preview of filtered data:")
    st.dataframe(filtered.head(200))


# Function to show the about section
def show_about():
    st.header("About this app")

    st.markdown(
        """
        This Uber Analytics dashboard was built during a beginner Streamlit workshop.

        **Technologies:**
        - Python, pandas
        - Streamlit for the web UI
        - Matplotlib, Seaborn, PyDeck for charts and maps

        **Data source:** Uber Ride Analytics Dashboard dataset (Kaggle).

        **Learn more:**
        - Web App Development Made Simple with Streamlit (Packt)
        - Official Streamlit docs: https://docs.streamlit.io/
        """
    )


if choice == "Overview":
    show_overview(uber_df)
elif choice == "Data Explorer":
    show_data_explorer(uber_df)
elif choice == "Visualizations":
    show_visualizations(uber_df)
elif choice == "Geo Maps":
    show_geo_maps(uber_df)
elif choice == "Filtered KPIs":
    show_filtered_kpis(uber_df)
else:
    show_about()
