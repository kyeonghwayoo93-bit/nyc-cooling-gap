-- Raw files to clean, typed tables. One row = one day, one tract, one neighborhood or one program window.

create or replace table stg_ed_daily as
select cast(END_DATE as date)              as day,
       year(cast(END_DATE as date))        as summer,
       cast(HEAT_ED_VISIT_COUNT as int)    as visits,
       cast(MAX_DAILY_TEMP as double)      as max_temp_f     -- higher of heat index and air temperature, LaGuardia
from read_csv([getvariable('raw') || '/ed_previous_years.csv', getvariable('raw') || '/ed_2026.csv'], header = true);

create or replace table stg_program_window as
select * from read_csv(getvariable('reference') || '/program_windows.csv', header = true);

create or replace table stg_tract_nta as
select cast(geoid as varchar) as tract, ntacode as nta, cdtacode as cdta, boroname as borough
from read_csv(getvariable('raw') || '/tract_to_nta.csv', header = true, all_varchar = true);

-- The source repeats one neighborhood (BX0802), so keep one row per code.
create or replace table stg_nta_hvi as
select NTACode as nta, any_value(GEONAME) as nta_name, cast(any_value(HVI_RANK) as int) as hvi
from read_csv(getvariable('raw') || '/hvi_nta.csv', header = true, all_varchar = true)
group by NTACode;

-- Census uses negative codes for suppressed values. They mark tracts with no occupied homes.
create or replace table stg_tract_ac as
select right(GEO_ID, 11)                                          as tract,
       greatest(coalesce(try_cast(HSE_OCC_E as double), 0), 0)    as households,
       greatest(coalesce(try_cast(NO_AC_E   as double), 0), 0)    as no_ac,
       greatest(coalesce(try_cast(NO_AC_M   as double), 0), 0)    as no_ac_moe90
from read_csv(getvariable('raw') || '/lace_tract.csv', header = true, all_varchar = true);

create or replace table stg_tract_tenure as
with t as (from read_csv(getvariable('raw') || '/acs_tenure_age.dat', header = true, delim = '|', all_varchar = true))
select right(GEO_ID, 11)          as tract,
       cast(B25007_E001 as int)   as occupied,
       cast(B25007_E002 as int)   as owners,
       cast(B25007_E012 as int)   as renters,
       cast(B25007_E008 as int) + cast(B25007_E009 as int) + cast(B25007_E010 as int) + cast(B25007_E011 as int)
     + cast(B25007_E018 as int) + cast(B25007_E019 as int) + cast(B25007_E020 as int) + cast(B25007_E021 as int)
                                  as householders_60_plus
from t;
