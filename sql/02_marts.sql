-- Tables the analysis reads.

-- One row per day: how much harm, and which protection was in force.
create or replace table mart_daily as
select d.*,
       w.closed                                            as aid_closed_on,
       d.day between w.opened and w.closed                 as aid_open,          -- main program (HEAP)
       coalesce(d.day between s.opened and s.closed, false) as small_aid_open,    -- asthma patients on one health plan
       d.max_temp_f >= 95                                  as alert_level_day,   -- generous: any day at 95 F or more
       strftime(d.day, '%m-%d') between '06-15' and '09-15' as in_law_season,    -- Local Law 23 of 2026, from 2030
       case when d.max_temp_f >= 90 then
            row_number() over (partition by d.summer, d.max_temp_f >= 90 order by d.day) end
                                                           as hot_day_number         -- 1 = first day at 90 F or more
from stg_ed_daily d
left join stg_program_window w on w.summer = d.summer and w.program = 'HEAP cooling'
left join stg_program_window s on s.summer = d.summer and s.program = 'Essential Plan cooling';

-- KPI: protection gap = share of visits on days with the main aid program closed and no alert-level heat.
create or replace view mart_summer_gap as
select coalesce(cast(summer as varchar), 'all') as summer,
       sum(visits)                                                                   as visits,
       sum(visits) filter (not aid_open) / sum(visits)                                as share_after_aid_closed,
       sum(visits) filter (not aid_open and not alert_level_day) / sum(visits)        as protection_gap,
       coalesce(sum(visits) filter (not aid_open and not small_aid_open and not alert_level_day), 0) / sum(visits)
                                                                                      as protection_gap_any_aid,
       sum(visits) filter (strftime(day, '%m-%d') > '08-31') / sum(visits)            as share_after_31_august,
       sum(visits) filter (not in_law_season) / sum(visits)                           as share_outside_law_season
from mart_daily
where aid_closed_on is not null
group by grouping sets ((summer), ())
order by 1;

-- One row per populated tract.
create or replace table mart_tract as
select a.tract, n.nta, h.nta_name, n.borough, h.hvi,
       a.households, a.no_ac, a.no_ac_moe90,
       t.owners, t.renters, t.occupied, t.householders_60_plus
from stg_tract_ac a
join stg_tract_nta n using (tract)
left join stg_nta_hvi h using (nta)
left join stg_tract_tenure t using (tract)
where a.households > 0;

-- Who a "high-risk neighborhoods first" rule reaches. The index covers residential neighborhoods only.
create or replace view mart_hvi as
select hvi, sum(households) as households, sum(no_ac) as no_ac,
       sum(no_ac) / sum(households)                          as no_ac_rate,
       sum(no_ac) / sum(sum(no_ac)) over ()                  as share_of_no_ac
from mart_tract
group by hvi
order by hvi;
