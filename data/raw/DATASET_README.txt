
This README file was generated on [2025-08-17] 
by [NASRIN KIANPOOR].
Last updated: [2025-08-17].


-------------------
GENERAL INFORMATION
-------------------
// Title of Dataset: Appliance-Level Electricity Consumption Dataset
// DOI: 10.18710/D3RK2I
// Contact Information
     // Name: Nasrin Kianpoor
     // Institution: UiT-The Arctic University of Norway, Faculty of Engineering Science and Technology, Department of Electrical Engineering
     // Email: Nasrin.kianpoor@uit.no
     // ORCID: https://orcid.org/0000-0003-2376-759X

     // Name: Bjarte Hoff
     // Institution: UiT-The Arctic University of Norway, Faculty of Engineering Science and Technology, Department of Electrical Engineering
     // Email: Bjarte.Hoff@uit.no
     // ORCID: 0000-0001-7328-3505

// Contributors: See metadata field Contributor.
// Data Type: Quantitative time-series data.
// Date of Collection: September 26, 2021 to October 19, 2021.
// Geographic location: Narvik, Norway (specific address anonymized for privacy).
// Funding sources: Supported by the Arctic Centre for Sustainable Energy (ARC), UiT-The Arctic University of Norway and Project "Transformation to a Renewable and Smart Rural Power System Community (RENEW)" under Grant 310026.

// Description of dataset: 
This dataset contains appliance-level electricity consumption measurements from a 2-person household in Northern Norway, collected over 24 days with 3,296 total measurements at 10-minute intervals. The data provides detailed insights into energy consumption patterns of various household appliances including electric vehicle charging station, heat pump, hot water tank, floor heating systems, dishwasher, stove, and electric oven. The dataset is representative of typical Northern Norwegian residential settings, characterized by electric heating dominance and modern appliance installations. This data was used in PhD thesis research on machine learning-based flexible and intelligent energy distribution systems for residential buildings and has been referenced in multiple peer-reviewed publications.

Related Publications:

Kianpoor, N. (2025). Machine Learning-Based Flexible and Intelligent Energy Distribution Systems for Residential Buildings. PhD Thesis, UiT-The Arctic University of Norway.
https://doi.org/10.1109/EEEIC/ICPSEurope57605.2023.10194779
https://doi.org/10.1109/TIA.2024.3396797

--------------------------
METHODOLOGICAL INFORMATION
--------------------------

// Description of sources and methods used for collection/generation of data: 
Data was collected from a detached house occupied by a 2-person household in Narvik, Northern Norway using Schneider Electric Power Tags installed on each outgoing circuit breaker. The overall electricity consumption was recorded at the main circuit breaker. A Raspberry Pi system gathered and stored measurement data in an InfluxDB database via the MODBUS TCP protocol. The measurement setup captured load current, voltage, and power factor readings at 10-minute sampling intervals across 14 different circuit breakers covering all major household appliances and systems, plus aggregate household consumption.

// Methods for processing the data: 
Raw data collected from the InfluxDB database was processed using Python. The processing involved data extraction, cleaning, and formatting into CSV files organized by circuit breaker. Each circuit breaker's measurements (current and power factor) were processed separately to maintain data integrity and facilitate appliance-level analysis. Data quality assurance procedures included validation of measurement ranges, identification of missing data points, and consistency checks across measurement parameters.

// Facility-, instrument- or software-specific information needed to interpret the data: 
Hardware: Schneider Electric Power Tags, Raspberry Pi, InfluxDB database
Software: Python for data processing and analysis
Communication Protocol: MODBUS TCP
Sampling Rate: 10-minute intervals
File Format: CSV (Comma Separated Values)

// Standards and calibration information: 

// Environmental/experimental conditions: 


// Describe any quality-assurance procedures performed on the data: 


--------------------
DATA & FILE OVERVIEW
--------------------
// File List: 

The dataset consists of CSV files organized by circuit breaker number and measurement type. Files are named according to the convention Circuit_X_Current.csv and Circuit_X_PF.csv for individual circuits, Circuit_0_Power.csv for aggregate consumption, and LXY_Voltage.csv for 3-phase voltage measurements:

Aggregate Household Consumption:
Circuit_0_Power.csv: Total household power consumption measurements (aggregate of all circuits)

Individual Circuit Current Measurements:

Circuit_1_Current.csv: Stove current measurements
Circuit_2_Current.csv: Light and outlets in entrance and outdoor areas current measurements
Circuit_3_Current.csv: Hot water tank current measurements
Circuit_4_Current.csv: Washing room (including washing machine and floor heating) current measurements
Circuit_5_Current.csv: Bathroom and hallway 2nd floor (including floor heating) current measurements
Circuit_6_Current.csv: Bedrooms 2nd floor (including 600W electric oven) current measurements
Circuit_7_Current.csv: Dishwasher and kitchen outlets current measurements
Circuit_8_Current.csv: Hallway 1st floor and kitchen lighting current measurements
Circuit_9_Current.csv: Heat pump current measurements
Circuit_10_Current.csv: Basement (including floor heating, portable electric oven, home office equipment) current measurements
Circuit_11_Current.csv: Living room lights and outlets current measurements
Circuit_12_Current.csv: Garage current measurements
Circuit_13_Current.csv: IT equipment in fuse box current measurements
Circuit_14_Current.csv: Electric vehicle charging station current measurements

Individual Circuit Power Factor Measurements:

Circuit_1_PF.csv: Stove power factor measurements
Circuit_2_PF.csv: Light and outlets in entrance and outdoor areas power factor measurements
Circuit_3_PF.csv: Hot water tank power factor measurements
Circuit_4_PF.csv: Washing room power factor measurements
Circuit_5_PF.csv: Bathroom and hallway 2nd floor power factor measurements
Circuit_6_PF.csv: Bedrooms 2nd floor power factor measurements
Circuit_7_PF.csv: Dishwasher and kitchen outlets power factor measurements
Circuit_8_PF.csv: Hallway 1st floor and kitchen lighting power factor measurements
Circuit_9_PF.csv: Heat pump power factor measurements
Circuit_10_PF.csv: Basement power factor measurements
Circuit_11_PF.csv: Living room lights and outlets power factor measurements
Circuit_12_PF.csv: Garage power factor measurements
Circuit_13_PF.csv: IT equipment in fuse box power factor measurements
Circuit_14_PF.csv: Electric vehicle charging station power factor measurements

3-Phase Voltage Measurements:

L12_Voltage.csv: Line-to-line voltage measurements between phases L1 and L2
L23_Voltage.csv: Line-to-line voltage measurements between phases L2 and L3
L31_Voltage.csv: Line-to-line voltage measurements between phases L3 and L1

Each CSV file contains time-series data with timestamps and corresponding measurement values at 10-minute intervals.

// Relationship between files, if important: 

All files represent measurements from the same household during the same time period (September 26 - October 19, 2021). The Circuit_0_Power.csv file contains the aggregate household consumption, which represents the sum of all individual circuit power consumptions. Individual circuit current and power factor measurements (Circuit_1-14) can be used to calculate individual circuit power consumption and compared against the aggregate data for validation. The 3-phase voltage measurements (L12, L23, L31) provide the electrical system's voltage characteristics that are common across all circuits.

// Is this an updated version of a dataset published on DataverseNO? no

    


-----------------------------------------
DATA-SPECIFIC INFORMATION FOR: [FILENAME]
-----------------------------------------

// Variable/Column List: 
For aggregate power measurement file (Circuit_0_Power.csv):

Column A (Time): Date and time of measurement (YYYY-MM-DD HH:MM:SS format)
Column B (Power): Total household power consumption in Watts (W), decimal separator: point
Units: Watts (W)
For current measurement files (Circuit_X_Current.csv):

Column A (Time): Date and time of measurement (YYYY-MM-DD HH:MM:SS format)
Column B (Current): Current measurement in Amperes (A), decimal separator: point
Units: Amperes (A)

For power factor measurement files (Circuit_X_PF.csv):

Column A (Time): Date and time of measurement (YYYY-MM-DD HH:MM:SS format)
Column B (Power Factor): Power factor measurement (dimensionless ratio), decimal separator: point
Units: Dimensionless ratio

For 3-phase voltage measurement files (LXY_Voltage.csv):

Column A (Time): Date and time of measurement (YYYY-MM-DD HH:MM:SS format)
Column B (Voltage): Line-to-line voltage measurement in Volts (V), decimal separator: point
Units: Volts (V)
Note: Represents voltage between two phases in a 3-phase electrical system

// Missing data codes: 
Missing or invalid measurements are represented as empty cells in the CSV files.

// Specialized formats or other abbreviations used: 


// Data List: 

// Contextual Information:


--------------------------
SHARING/ACCESS INFORMATION
--------------------------
// Licenses/Restrictions: See Terms tab.
// Links to publications that cite or use the data: See metadata field Related Publication.
https://doi.org/10.1109/EEEIC/ICPSEurope57605.2023.10194779
https://doi.org/10.1109/TIA.2024.3396797

// Links/relationships to related data sets: See metadata field Related Dataset.

// Data sources:Original data collected specifically for this research

// Recommended citation: See citation generated by repository.

