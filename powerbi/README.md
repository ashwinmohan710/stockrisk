# Power BI report

`daily.csv` is one row per product per day of the replay, written by `python -m scripts.build`.

1. In Power BI Desktop, choose Get data, then Text/CSV, and pick `daily.csv`. Name the table `Daily`.
2. Add the measures from `measures.dax`.
3. A useful first page: a card each for Fill Rate and Margin Lost, a line chart of Stock At Close by date,
   a bar chart of Margin Lost by product, and a slicer on product.

The `.pbix` file is not included because it has to be saved from Power BI Desktop.
