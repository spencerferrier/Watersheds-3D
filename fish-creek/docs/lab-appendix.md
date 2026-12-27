# Lab appendix

This page is for people who maintain the model. Its labels do not appear in the app.

- **Fact:** published or measured. The source is named.
- **Inference:** worked out from evidence. It could change with better evidence.
- **Open:** not settled.

## Statements in the tour

| Statement | Label |
| --- | --- |
| Mussel counts, easements, settlement amounts, 1880 county farm totals | Fact, as published |
| Land cover shares for 1993 and today | Fact, from satellite classes that carry some error |
| Land cover shares for 1880 across the whole watershed | Inference. The census counts all of Steuben County, not the watershed |
| Land cover about 1820 | Inference. The state map covers the Indiana side only |
| Land cover in the ice age | Inference, from glacial geology |
| Slow pressure from the land explains the middle creek better than the spill | Inference |
| The course of the creek before modern mapping | Open. Every era uses today's course |
| The two 2075 views | Scenarios, not forecasts |

## Statements in the 3D model

| Statement | Label |
| --- | --- |
| Ground height, and the course and water level of the creek | Fact, from lidar flown in 2017 (Indiana) and 2019 (Ohio) |
| Tree positions and heights today | Fact where the lidar shows a crown. The kind of tree is Inference |
| Trees in every other era | Inference, placed from that era's land cover |
| Riffles | Inference, from steeper places in the lidar water level |
| The creek bed and water depth | Inference. Lidar does not see through water |
| Crops today | Fact, from the USDA 2025 crop map. Where that map is blank the crop is Inference |
| Field shapes in 1880 | Inference, laid out on the survey section grid |
| Farmsteads and bridges in 1880 | Inference. They are typical, not mapped |
| Roads and buildings in 1993 and 2075 | Inference. Today's are shown |
| Ground level in past eras | Inference. Today's ground is shown in every era |
| Where the 1993 diesel ran | Fact for the place it entered and the lower creek. Its look on the water is Inference |

## The Artic gage

**Fact.** USGS lists two gages with nearly the same name.

| Gage | Drainage | Along the mapped channel | On the published mile table | Daily flow |
| --- | --- | --- | --- | --- |
| 04177800, Fish Creek nr Artic | 95.8 sq mi | 10.2 mi | 9.7 mi | none in the USGS daily record |
| 04177810, Fish Creek near Artic | 98.0 sq mi | 6.6 mi | 6.4 mi | April 8, 1998 to December 5, 2007 |

**Fact.** The 2009 study by Simon and others uses river mile 8.3 as a biological sampling site.

**Inference.** The survey's "Artic gage at mile 8.3, 1988 to 2007" joined the sampling site to the gage, and 1988 is a slip for 1998.

**Decision.** The stop stays at river mile 8.3. Its text now names the gage as a separate place, with the dates 1998 to 2007.
`gis/scripts/65_gage_miles.py` repeats the measurement.

## Lakes that rose or fell

**Fact.** Written accounts give two changes in the watershed. A mill dam raised Hamilton Lake about nine feet in 1837 (1955 county history; USGS Water-Supply Paper 1363), and a ditch lowered Ball Lake about four feet in 1890 (1955 county history).

**Fact.** The survey plats of 1831 draw Hamilton Lake at about 575 acres. It covers about 835 today.

**Inference.** The ice age and 1820 views use the 1831 outline. The surveyors measured where their lines crossed the shore and sketched the rest, so the shape is approximate, and the plants on the ground around it are estimated.

**Open.** The 1955 history says the dam joined three lakes into one, but the 1831 plats draw a single lake.

## Still open

- **Length of the creek.** The mapped channel is 37.7 miles long, and the published table ends at 36.5. The app uses the published miles.
- **Size of the watershed.** Published figures are about 110 and 123 square miles.
- **Old bends.** Did the creek move, or was it straightened? The 1863, 1880 and 1894 maps would need to be lined up with early aerial photos.
- **The widened pond on the 1863 DeKalb map.** Was it a millpond?
- **Treaties.** Which treaty covered each township along the creek?
- **Silt and phosphorus.** Which fields and tributaries send the most?
- **Mussels.** What is the current federal status of the salamander mussel, and is the white catspaw gone?
