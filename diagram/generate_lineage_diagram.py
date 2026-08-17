"""
generate_lineage_diagram.py

Deliverable 1: "A data-lifecycle/lineage diagram for the project."
(Step 2 of the task: "Draw the flow from source to final report as a simple diagram.")

Renders a Graphviz diagram showing:
  - every raw source, its update cadence, and its owning system
  - each transformation stage and its owner
  - the final decision-grade report
  - retirement/retention notes

Outputs:
  - diagram/lineage_diagram.png   (raster, easy to view/embed)
  - diagram/lineage_diagram.svg   (vector)
  - diagram/lineage_diagram.gv    (raw DOT source -- can be pasted into
                                    draw.io/Excalidraw-compatible tools too)
"""

from pathlib import Path
import graphviz

OUT_DIR = Path(__file__).resolve().parent

g = graphviz.Digraph("data_lifecycle", format="png")
g.attr(rankdir="LR", fontname="Helvetica", fontsize="11", bgcolor="white", pad="0.4")
g.attr("node", fontname="Helvetica", fontsize="10")
g.attr("edge", fontname="Helvetica", fontsize="9")

# --- SOURCES (where data is born) ------------------------------------------
with g.subgraph(name="cluster_sources") as c:
    c.attr(label="1. SOURCES  (where data is born)", style="rounded", color="#4472C4", fontcolor="#4472C4")
    c.attr("node", shape="cylinder", style="filled", fillcolor="#DCE6F5", color="#4472C4")
    c.node("orders_db", "Orders DB\n(transactional)\nupdates: REAL-TIME\nowner: Sales/Eng")
    c.node("crm", "CRM System\ncustomers\nupdates: DAILY batch\nowner: CRM Team")
    c.node("web", "Clickstream /\nWeb Analytics\nupdates: HOURLY\nowner: Marketing")
    c.node("pim", "Product Catalog\n(PIM/Inventory)\nupdates: WEEKLY\nowner: Inventory Team")

# --- INGEST / VALIDATE -------------------------------------------------------
g.attr("node", shape="box", style="filled,rounded", fillcolor="#FCE4D6", color="#ED7D31")
g.node("validate", "VALIDATE\n(nulls, dupes,\nreferential checks)\nowner: Data Engineering")

# --- TRANSFORM stages ---------------------------------------------------------
with g.subgraph(name="cluster_transform") as c:
    c.attr(label="2. TRANSFORM  (who owns each stage)", style="rounded", color="#ED7D31", fontcolor="#ED7D31")
    c.attr("node", shape="box", style="filled,rounded", fillcolor="#FCE4D6", color="#ED7D31")
    c.node("clean_orders", "Clean Orders\ndedupe + FX normalize\nowner: Data Engineering")
    c.node("clean_customers", "Clean Customers\nfill nulls, cast types\nowner: CRM / Data Eng")
    c.node("clean_web", "Clean Web Events\ndrop anonymous rows\nowner: Marketing/WebAn")

g.attr("node", shape="box", style="filled,rounded", fillcolor="#E2EFDA", color="#70AD47")
g.node("aggregate", "AGGREGATE\njoin + compute daily KPIs\nowner: Analytics")

# --- STORE / SERVE ------------------------------------------------------------
g.attr("node", shape="box3d", style="filled", fillcolor="#D9E1F2", color="#4472C4")
g.node("processed", "data/processed/\n*.csv (staged tables)")

g.attr("node", shape="note", style="filled", fillcolor="#FFF2CC", color="#BF9000")
g.node("final_report", "final_report.csv\n(SOURCE OF TRUTH\nfor KPIs)\nowner: Analytics")

g.attr("node", shape="component", style="filled", fillcolor="#FFE6F0", color="#C00060")
g.node("dashboard", "Dashboard\n(dashboard_output/\ndashboard.png + .html)")

# --- RETIRE / RETENTION --------------------------------------------------------
g.attr("node", shape="folder", style="filled", fillcolor="#EDEDED", color="#7F7F7F")
g.node("retention", "RETENTION\nraw: 90 days\nprocessed: 1 year\nPII (customer_id/region)\nmasked after 180 days\nowner: Data Eng + Compliance")

# --- edges: the actual flow ----------------------------------------------------
g.edge("orders_db", "validate")
g.edge("crm", "validate")
g.edge("web", "validate")
g.edge("pim", "validate")

g.edge("validate", "clean_orders")
g.edge("validate", "clean_customers")
g.edge("validate", "clean_web")

g.edge("clean_orders", "aggregate")
g.edge("clean_customers", "aggregate")
g.edge("clean_web", "aggregate")
g.edge("pim", "aggregate", style="dashed", label="category lookup")

g.edge("aggregate", "processed")
g.edge("processed", "final_report")
g.edge("final_report", "dashboard")

g.edge("processed", "retention", style="dotted", color="#7F7F7F")
g.edge("orders_db", "retention", style="dotted", color="#7F7F7F")

g.render(OUT_DIR / "lineage_diagram", format="png", cleanup=True)
g.render(OUT_DIR / "lineage_diagram", format="svg", cleanup=True)
(OUT_DIR / "lineage_diagram.gv").write_text(g.source)

print("Diagram written:")
print(" -", OUT_DIR / "lineage_diagram.png")
print(" -", OUT_DIR / "lineage_diagram.svg")
print(" -", OUT_DIR / "lineage_diagram.gv")
