# Gallery

27 plots and one animation from the mission analysis. Every plot is drawn from the same models and results as the report and workbook,
rebuilt by `python tools/build_gallery.py` (slow results are cached in `data/gallery_cache/`). The spacecraft picture (g27) is a concept sketch, not a CAD model.
The seven report figures are in [`figures/`](figures/).

## Orbit and ground tracks

![g01_orbit_3d.png](figures/gallery/g01_orbit_3d.png)

**g01_orbit_3d**: One revolution of the orbit, at the moment the satellite passes over Kenya in the late morning. The near-polar plane keeps a fixed angle to the Sun all year (sun-synchronous); Kenya is outlined in orange.

![g02_world_groundtrack.png](figures/gallery/g02_world_groundtrack.png)

**g02_world_groundtrack**: One day of ground track. Orange dots are the daylight (imaging) half of each orbit; navy dots are the night half.

![g10_node_local_time.png](figures/gallery/g10_node_local_time.png)

**g10_node_local_time**: Check that the orbit is sun-synchronous: the descending node keeps a steady local time for a year.

## Ground-station passes

![g03_skyplots.png](figures/gallery/g03_skyplots.png)

**g03_skyplots**: Sky plots of all passes in one week. Tracks run roughly north-south because the orbit is near-polar.

![g04_elevation_one_day.png](figures/gallery/g04_elevation_one_day.png)

**g04_elevation_one_day**: Elevation over one day: two groups of passes, one in the morning (UTC+3 local ~10:30) and one late evening.

![g05_pass_statistics.png](figures/gallery/g05_pass_statistics.png)

**g05_pass_statistics**: Pass statistics over 60 days. Most passes are low; long passes need high elevation.

![g23_range_and_path_loss.png](figures/gallery/g23_range_and_path_loss.png)

**g23_range_and_path_loss**: Slant range and free-space loss against elevation: the horizon costs about 10 dB compared with overhead.

## Imaging coverage of Kenya

![g06_revisit_timeline.png](figures/gallery/g06_revisit_timeline.png)

**g06_revisit_timeline**: Each dot is one daylight imaging opportunity; darker dots need less off-nadir pointing (sharper images).

![g07_coverage_heatmap_kenya.png](figures/gallery/g07_coverage_heatmap_kenya.png)

**g07_coverage_heatmap_kenya**: Number of daylight imaging opportunities per 0.25 deg cell over 60 days (range 7-10). Orange dots: the ten targets.

![g08_kenya_strip_passes.png](figures/gallery/g08_kenya_strip_passes.png)

**g08_kenya_strip_passes**: Every daylight strip the camera records over Kenya in 60 days. Tracks drift west day by day and fill in the country.

![g28_orbit_animation.gif](figures/gallery/g28_orbit_animation.gif)

**g28_orbit_animation**: Animation: ten days of passes over East Africa. Daylight tracks (orange) are imaging chances; night tracks are still used for downlink.

## Sunlight and eclipse

![g09_beta_and_eclipse_year.png](figures/gallery/g09_beta_and_eclipse_year.png)

**g09_beta_and_eclipse_year**: Beta angle and eclipse duration over the first year. A 10:30 orbit never escapes eclipse: about 35 minutes of every orbit are dark.

## Orbital lifetime and the Taifa-1 check

![g11_solar_activity_input.png](figures/gallery/g11_solar_activity_input.png)

**g11_solar_activity_input**: The solar-flux input to the drag model: observed data, NOAA's forecast to 2030, then cycle 25 replayed as an assumption.

![g12_density_profiles.png](figures/gallery/g12_density_profiles.png)

**g12_density_profiles**: Air density against altitude at solar minimum, moderate and maximum activity (NRLMSIS 2.1).

![g13_lifetime_map.png](figures/gallery/g13_lifetime_map.png)

**g13_lifetime_map**: Lifetime over altitude and ballistic coefficient. The orange bar (475 km, all plausible B) sits between the 3-year and 8-year limits.

![g14_launch_year_sensitivity.png](figures/gallery/g14_launch_year_sensitivity.png)

**g14_launch_year_sensitivity**: Lifetime from 475 km against launch year. Even the light, high-drag case lasts 3 years only for launches in 2027-2030; launching towards the next solar maximum would need a higher orbit.

![g15_taifa1_prediction_error.png](figures/gallery/g15_taifa1_prediction_error.png)

**g15_taifa1_prediction_error**: Taifa-1 lifetime predicted for four assumed masses, against the real 740 days in orbit.

## Power

![g16_power_busiest_day.png](figures/gallery/g16_power_busiest_day.png)

**g16_power_busiest_day**: Power and battery over the busiest imaging day of the 60-day run, with eclipse, imaging and downlink periods marked.

![g17_battery_soc_distribution.png](figures/gallery/g17_battery_soc_distribution.png)

**g17_battery_soc_distribution**: How long the battery spends at each charge level over 60 days, for both solar-panel options.

![g18_power_by_load.png](figures/gallery/g18_power_by_load.png)

**g18_power_by_load**: Orbit-average power by load. The X-band transmitter draws 12 W but runs only ~1 % of the time.

![g19_solar_panel_trade.png](figures/gallery/g19_solar_panel_trade.png)

**g19_solar_panel_trade**: Orbit-average generation for both panel options against the load and the 20 % margin line.

## Mass

![g20_mass_budget.png](figures/gallery/g20_mass_budget.png)

**g20_mass_budget**: Mass by subsystem, the 10 % margin, and the 6.00 kg 3U limit.

## Downlink

![g21_adaptive_rate_one_pass.png](figures/gallery/g21_adaptive_rate_one_pass.png)

**g21_adaptive_rate_one_pass**: One overhead Malindi pass: elevation, range, and the X-band rate chosen at each moment.

![g22_daily_downlink_vs_demand.png](figures/gallery/g22_daily_downlink_vs_demand.png)

**g22_daily_downlink_vs_demand**: Downlink capacity day by day against what imaging Kenya needs, and the regional growth case.

## Detumbling

![g24_detumble_one_case.png](figures/gallery/g24_detumble_one_case.png)

**g24_detumble_one_case**: One detumbling case: the three spin components die away while the coils push against them, saturating (dashed) at first.

![g25_magnetic_field_map.png](figures/gallery/g25_magnetic_field_map.png)

**g25_magnetic_field_map**: Field strength the magnetorquers work against: about twice as strong near the poles as at the equator.

## Requirements and spacecraft

![g26_requirement_headroom.png](figures/gallery/g26_requirement_headroom.png)

**g26_requirement_headroom**: Headroom for each requirement. The long-life bound (MR-04, 6 %) and ground resolution (MR-02, 10 %) are the tightest; data capacity and power have the most room.

![g27_spacecraft_concept.png](figures/gallery/g27_spacecraft_concept.png)

**g27_spacecraft_concept**: Concept sketch of the baseline 3U: camera on one end, body-mounted cells on four sides, X-band patch and UHF antennas on the other end. Not to engineering detail.
