# app.py: dash app over week-9 database; two pages --> runs list and one run results 
# python3 dashboard/app.py runs.db [port]     
# opens http://127.0.0.1:8050
import os
import sqlite3
import sys
from urllib.parse import parse_qs

import dash_ag_grid as dag
import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, State, callback, ctx, dcc, html

# database and port come from command line; tests give their own
DB = sys.argv[1] if len(sys.argv) > 1 else "runs.db"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8050

# q1.sql in db/queries/, next to dashboard/
HERE = os.path.dirname(os.path.abspath(__file__))
Q1 = os.path.join(HERE, "..", "db", "queries", "q1.sql")


def query(sql, params=()):
    # new connection per call; dash runs each callback in its own thread --> can't share one connection
    con = sqlite3.connect(DB)
    try:
        return pd.read_sql_query(sql, con, params=params)
    finally:
        con.close()


def records(df):
    # dataframe --> list of dicts for AG Grid; NaN --> None so it turns into JSON null
    return df.astype(object).where(df.notna(), None).to_dict("records")


def grid(grid_id, df):
    # AG Grid: rows in rowData, columns in columnDefs (not data/columns; those are DataTable's names)
    return dag.AgGrid(
        id=grid_id,
        rowData=records(df),
        columnDefs=[{"field": c} for c in df.columns],
        columnSize="sizeToFit",
    )


def site_type(ref, alt):
    # comma in alt --> multiallelic; one base each --> SNP; anything else --> indel
    if "," in alt:
        return "multiallelic"
    if len(ref) == 1 and len(alt) == 1:
        return "SNP"
    return "indel"


def titv(ref, alt):
    # A<->G and C<->T are transitions; any other SNP change is a transversion
    return "transition" if {ref.upper(), alt.upper()} in ({"A", "G"}, {"C", "T"}) else "transversion"


def sites(run_id):
    # the run's sites, plus two computed columns: type for every site, titv for SNPs only
    df = query(
        "SELECT chrom, pos, ref, alt, qual, filter FROM variants WHERE run_id = ?",
        (run_id,),
    )
    df["type"] = [site_type(r, a) for r, a in zip(df["ref"], df["alt"])]
    df["titv"] = [
        titv(r, a) if t == "SNP" else None for r, a, t in zip(df["ref"], df["alt"], df["type"])
    ]
    return df


# suppress_callback_exceptions: results page's components exist only after page callback draws them
app = Dash(__name__, suppress_callback_exceptions=True)
app.layout = html.Div([
    dcc.Location(id="url"),
    html.Div(id="page"),
])


def runs_page():
    # q1.sql's answer in runs-table, and one link per run above it
    with open(Q1) as f:
        runs = query(f.read())
    links = [
        html.Li(dcc.Link(r, href=f"/results?run={r}")) for r in runs["run_id"]
    ]
    return html.Div([
        html.H1("My variant-call runs"),
        html.P("Click a run to see its results."),
        html.Ul(links),
        grid("runs-table", runs),
    ])


def results_page(run_id):
    # one run: samples table, five plots, sites table
    samples = query(
        "SELECT rs.sample_id, rs.condition, s.phenotype, s.is_synthetic_phenotype "
        "FROM run_samples AS rs JOIN samples AS s ON s.sample_id = rs.sample_id "
        "WHERE rs.run_id = ? ORDER BY rs.sample_id",
        (run_id,),
    )
    df = sites(run_id)
    snps = df[df["type"] == "SNP"]

    # count plots: histogram of values --> one bar per category; df["filter"] not df.filter (that's a pandas method)
    fig_filter = px.histogram(df, x="filter", title="How many sites passed, and why did the others fail?")
    fig_type = px.histogram(df, x="type", title="How many SNPs, indels and multiallelic sites?")
    fig_titv = px.histogram(snps, x="titv", title="Among SNPs, how many transitions and transversions?")
    # value plots: drawn from raw values, every site's qual and pos
    fig_qual = px.histogram(df, x="qual", title="How confident are the calls?")
    fig_pos = px.histogram(df, x="pos", title="Where along the region are the sites?")

    return html.Div([
        dcc.Link("< all runs", href="/"),
        html.H1(f"Run {run_id}"),
        html.H2("Samples"),
        html.P("Phenotypes in this course are synthetic (made up); see is_synthetic_phenotype."),
        grid("samples-table", samples),
        html.H2("Plots"),
        html.P("Click a bar of the filter, type or Ti/Tv plot to narrow the sites table below."),
        dcc.Graph(id="plot-filter", figure=fig_filter),
        dcc.Graph(id="plot-type", figure=fig_type),
        dcc.Graph(id="plot-titv", figure=fig_titv),
        dcc.Graph(id="plot-qual", figure=fig_qual),
        dcc.Graph(id="plot-position", figure=fig_pos),
        html.H2("Sites"),
        grid("sites-table", df[["chrom", "pos", "ref", "alt", "qual", "filter"]]),
    ])


@callback(Output("page", "children"),
          Input("url", "pathname"), Input("url", "search"))
def show_page(pathname, search):
    # address bar is the input: /results?run=<run_id> --> results page; anything else --> runs page
    if pathname == "/results":
        run = parse_qs((search or "").lstrip("?")).get("run", [None])[0]
        if run:
            return results_page(run)
    return runs_page()


@callback(Output("sites-table", "rowData"),
          Input("plot-filter", "clickData"),
          Input("plot-type", "clickData"),
          Input("plot-titv", "clickData"),
          State("url", "search"))
def narrow_sites(filter_click, type_click, titv_click, search):
    # a click on a bar keeps only that bar's sites; before any click --> all sites
    run = parse_qs((search or "").lstrip("?")).get("run", [None])[0]
    df = sites(run)
    # ctx.triggered_id says which plot was clicked; column = the plot's category column
    clicks = {"plot-filter": (filter_click, "filter"),
              "plot-type": (type_click, "type"),
              "plot-titv": (titv_click, "titv")}
    if ctx.triggered_id in clicks:
        click, column = clicks[ctx.triggered_id]
        if click:
            point = click["points"][0]
            # histogram bar --> name in "x"; bar chart or pie --> "label"
            name = point.get("x", point.get("label"))
            df = df[df[column] == name]
    return records(df[["chrom", "pos", "ref", "alt", "qual", "filter"]])


if __name__ == "__main__":
    app.run(port=PORT, debug=True)
