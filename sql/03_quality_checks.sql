-- Each check returns offending rows. Zero rows = pass.

-- check: one row per day
select day from stg_ed_daily group by day having count(*) > 1;

-- check: at most two days missing in June to August (known: August 15 and 18, 2025)
select summer, count(*) from stg_ed_daily where month(day) between 6 and 8 group by summer having count(*) < 90;

-- check: visits and temperatures are plausible
select * from stg_ed_daily where visits is null or visits < 0 or max_temp_f is null or max_temp_f not between 30 and 125;

-- check: aid windows are in order, inside their year, and sourced
select * from stg_program_window
where closed <= opened or year(opened) <> summer or year(closed) <> summer or source_url is null;

-- check: joining programs did not multiply days
select 1 where (select count(*) from mart_daily) <> (select count(*) from stg_ed_daily);

-- check: tract key is unique after joins
select tract from mart_tract group by tract having count(*) > 1;

-- check: no populated tract was lost when neighborhoods were attached
select 1 where abs((select sum(households) from mart_tract) - (select sum(households) from stg_tract_ac)) > 0.5;

-- check: homes without air conditioning never exceed homes
select * from mart_tract where no_ac > households;

-- check: under 1 percent of households sit outside the index
select 1 where (select sum(households) filter (hvi is null) / sum(households) from mart_tract) > 0.01;

-- check: owners and renters add up to occupied homes
select * from stg_tract_tenure where owners + renters <> occupied;
