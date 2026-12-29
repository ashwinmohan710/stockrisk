-- Turn raw invoice lines into real daily demand per product.
drop table if exists cancels;
create table cancels as
select customer, sku, -qty as qty, day from lines where invoice like 'C%';
create index cancels_match on cancels (customer, sku, qty, day);

-- A sale that the same customer later cancelled in full was never real demand.
drop table if exists sales;
create table sales as
select s.sku, s.name, s.qty, s.day, s.price
from lines s
where s.invoice not like 'C%'
  and s.qty > 0
  and s.price > 0
  and s.sku glob '[0-9][0-9][0-9][0-9][0-9]*'  -- drops postage, fees and manual entries
  and not exists (
    select 1 from cancels c
    where c.customer = s.customer and c.sku = s.sku and c.qty = s.qty and c.day >= s.day
  );

drop table if exists daily;
create table daily as
select sku, day, sum(qty) as units, sum(qty * price) as revenue
from sales
group by sku, day;

-- The most common description is the product's name.
drop table if exists products;
create table products as
with named as (
  select sku, name, count(*) as n,
         row_number() over (partition by sku order by count(*) desc, name) as pick
  from sales where name is not null group by sku, name
)
select sku, name from named where pick = 1;
