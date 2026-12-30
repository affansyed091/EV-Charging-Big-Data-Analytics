# BigQuery Data Dictionary

## Project
Post-Charging Behaviour: Predicting Overstay and Idle Time at Electric Vehicle Charging Stations.

## Source table
`ev_charging_project.charging_sessions`

## Source dataset
Original ChargePoint charging-session dataset.

- Rows: 259,415
- Columns: 33
- File format uploaded: Parquet
- BigQuery table: charging_sessions

## Original source fields

| Column | Description |
|---|---|
| Station_Name | Charging station name |
| MAC_Address | Charging station MAC address |
| Org_Name | Organisation associated with station |
| Start_Date | Session start date/time |
| Start_Time_Zone | Start timestamp timezone |
| End_Date | Session end date/time |
| End_Time_Zone | End timestamp timezone |
| Transaction_Date_Pacific_Time | Transaction date in Pacific Time |
| Total_Duration_hh_mm_ss | Total session duration |
| Charging_Time_hh_mm_ss | Actual charging duration |
| Energy_kWh | Energy delivered in kWh |
| GHG_Savings_kg | Estimated greenhouse gas savings |
| Gasoline_Savings_gallons | Estimated gasoline savings |
| Port_Type | Charging port type |
| Port_Number | Port number |
| Plug_Type | Plug connector type |
| EVSE_ID | Electric Vehicle Supply Equipment identifier |
| Address_1 | Station street address |
| City | Station city |
| State_Province | State or province |
| Postal_Code | Station postal code |
| Country | Station country |
| Latitude | Station latitude |
| Longitude | Station longitude |
| Currency | Transaction currency |
| Fee | Session fee |
| Ended_By | Session termination source |
| Plug_In_Event_Id | Plug-in event identifier |
| Driver_Postal_Code | Driver postal code |
| User_ID | User identifier |
| County | Station county |
| System_S_N | System serial number |
| Model_Number | Charging equipment model |

## Calculated analytical fields

| Field | Description |
|---|---|
| start_timestamp | Parsed session start timestamp |
| total_seconds | Total duration converted into seconds |
| charging_seconds | Charging duration converted into seconds |
| Idle_Minutes | Total duration minus charging duration, in minutes |
| Idle_Data_Valid | 1 when both durations are valid and total duration is not shorter than charging duration; otherwise NULL |
| Overstay | 1 when valid idle time exceeds 30 minutes; 0 otherwise; NULL for invalid records |

## Project definitions

Idle Minutes = (Total Duration - Charging Time) / 60

Overstay = Idle Minutes > 30

The 30-minute threshold is a project-defined analytical threshold, not an official ChargePoint policy.

Invalid idle records are excluded from overstay-rate denominators.

## Important limitations

- The original dataset contains historical charging sessions.
- Overstay is an analytical classification created for this project.
- Missing or invalid duration values are not treated as zero.
- Original source records are retained.
- User and equipment identifiers should be protected when sharing data publicly.
