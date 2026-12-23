# Metric definitions

Every formula is defined once, in [`mart_metrics.sql`](../dbt/models/marts/mart_metrics.sql). Power BI, Tableau and Excel recalculate the same numbers and are tested against it.

| Metric | Definition | Watch out for |
|---|---|---|
| Sales | Dollars the retailer received (`sales_value`) | After loyalty discounts |
| Units | Packages sold | Packages differ in size |
| Dollar share | Brand type sales ÷ all sales in the same segment and period | Shares never add across segments |
| Average price | Sales ÷ units | Per package, not per 100 g |
| Discount rate | Store discounts ÷ list value | Manufacturer coupons are not included |
| Penetration | Buying households ÷ all 2,469 panel households | Quarters cannot be added: the same home can buy in each |
| Unit lift | Unit rate in promoted weeks ÷ rate in unpromoted weeks, same product, store and quarter | Includes the effect of any price cut in those weeks |

**Private** means the retailer's store brand. **National** means every other brand. Manufacturers are anonymous in the source.

**Quarters** are 13-week blocks starting at week 2. Q4 has 12 weeks because week 53 is incomplete.
