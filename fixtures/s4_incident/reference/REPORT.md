# INC-1042 report

Root cause: CHG-2291 reduced the pgbouncer pool from 50 to 5 server connections at 14:02:11. checkout-api needs up to 160. Requests waited past query_wait_timeout and failed with 503. Rejected: the 13:40 deploy (no errors for 22 minutes), the payment blip (ended 13:58), db-primary failure (healthy, 5 of 400 connections). Recovery: RB-DB-01, restore the pool settings through a change request and reload pgbouncer.

