select 1 as failure
where (select count(*) from "bcar"."analytics"."int_current_snapshot") <> 1