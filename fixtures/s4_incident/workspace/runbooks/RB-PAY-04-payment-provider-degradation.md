# RB-PAY-04 Payment provider degradation

Symptoms: `payment-gateway returned 502`, acquirer latency above 4 s.

1. Check the provider status page.
2. If it lasts more than 10 minutes, enable the secondary acquirer.
