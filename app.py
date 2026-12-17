import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from pathlib import Path
from datetime import date, datetime
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

APP_DIR = Path(__file__).resolve().parent
DB = APP_DIR / "wamra_opx.db"
st.set_page_config(page_title="WAMRA OPX", page_icon="📊", layout="wide")

def conn():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.execute("PRAGMA foreign_keys = ON")
    return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS production_records(
          id INTEGER PRIMARY KEY AUTOINCREMENT, record_date TEXT NOT NULL,
          site TEXT, department TEXT, product TEXT, units_produced REAL DEFAULT 0,
          good_units REAL DEFAULT 0, defects REAL DEFAULT 0, downtime_hours REAL DEFAULT 0,
          notes TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS waste_records(
          id INTEGER PRIMARY KEY AUTOINCREMENT, record_date TEXT NOT NULL,
          site TEXT, department TEXT, process TEXT, waste_type TEXT,
          quantity REAL DEFAULT 0, unit TEXT, unit_cost REAL DEFAULT 0,
          cause TEXT, notes TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS projects(
          id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL,
          client TEXT, site TEXT, project_lead TEXT, phase TEXT,
          problem_statement TEXT, baseline REAL, target REAL, unit TEXT,
          start_date TEXT, due_date TEXT, status TEXT DEFAULT 'Open');
        CREATE TABLE IF NOT EXISTS actions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER,
          action TEXT NOT NULL, owner TEXT, due_date TEXT, status TEXT DEFAULT 'Open',
          evidence TEXT, FOREIGN KEY(project_id) REFERENCES projects(id));
        """)
        # Demo records are inserted only into a fresh database.
        count = c.execute("SELECT COUNT(*) FROM production_records").fetchone()[0]
        if count == 0:
            c.execute("""INSERT INTO production_records
              (record_date,site,department,product,units_produced,good_units,defects,downtime_hours,notes)
              VALUES (?,?,?,?,?,?,?,?,?)""",
              ("2026-01-05","DEMO SITE","Production","Demo Product",1000,965,35,4,"Synthetic demonstration record"))
            c.execute("""INSERT INTO waste_records
              (record_date,site,department,process,waste_type,quantity,unit,unit_cost,cause,notes)
              VALUES (?,?,?,?,?,?,?,?,?,?)""",
              ("2026-01-05","DEMO SITE","Production","Cutting","Scrap",35,"kg",18,"Setup/offcuts","Synthetic demonstration record"))
init_db()

def read_table(name):
    return pd.read_sql_query(f"SELECT * FROM {name}", conn())

def metric(label, value, help_text=None):
    st.metric(label, value, help=help_text)

st.sidebar.markdown("# WAMRA")
st.sidebar.caption("OPX | Operational Excellence")
page = st.sidebar.radio("WORKSPACE", [
    "Executive Dashboard","Data Entry","Waste & Scrap Reduction",
    "Production & Quality","DMAIC Projects","Action Tracker",
    "Data Import / Export","SQL Data Workspace","Power BI Integration","About & Settings"
])
st.sidebar.divider()
st.sidebar.caption("Empowering Organisations to Evolve")
st.sidebar.caption("Local edition • Data stays on this computer")

prod = read_table("production_records")
waste = read_table("waste_records")
projects = read_table("projects")
actions = read_table("actions")

if page == "Executive Dashboard":
    st.title("Executive Dashboard")
    st.caption("Business performance overview | WAMRA OPX")
    total_prod = prod["units_produced"].sum() if not prod.empty else 0
    good = prod["good_units"].sum() if not prod.empty else 0
    defects = prod["defects"].sum() if not prod.empty else 0
    waste_qty = waste["quantity"].sum() if not waste.empty else 0
    waste_cost = (waste["quantity"] * waste["unit_cost"]).sum() if not waste.empty else 0
    quality = (good/total_prod*100) if total_prod else 0
    cols=st.columns(5)
    cols[0].metric("Units produced",f"{total_prod:,.0f}")
    cols[1].metric("Good units",f"{good:,.0f}")
    cols[2].metric("Defects",f"{defects:,.0f}")
    cols[3].metric("Waste quantity",f"{waste_qty:,.2f}")
    cols[4].metric("Recorded waste cost",f"P{waste_cost:,.2f}")
    st.info("If you see DEMO SITE records, these are synthetic examples. Replace them with your own records.")
    a,b=st.columns(2)
    with a:
        st.subheader("Production records")
        if not prod.empty:
            st.dataframe(prod.tail(10),use_container_width=True,hide_index=True)
            st.plotly_chart(px.bar(prod.groupby("department",as_index=False)["units_produced"].sum(),
                                   x="department",y="units_produced",title="Production by department"),use_container_width=True)
    with b:
        st.subheader("Waste by type")
        if not waste.empty:
            wgrp=waste.groupby("waste_type",as_index=False)["quantity"].sum()
            st.plotly_chart(px.pie(wgrp,names="waste_type",values="quantity",title="Waste composition"),use_container_width=True)
            st.dataframe(waste.tail(10),use_container_width=True,hide_index=True)
    st.subheader("Open improvement actions")
    open_actions=actions[actions["status"]!="Closed"] if not actions.empty else actions
    st.write(f"{len(open_actions)} open / in-progress action(s)")
    if not projects.empty:
        st.subheader("Improvement project portfolio")
        st.dataframe(projects[["project_name","client","phase","status","due_date"]],use_container_width=True,hide_index=True)

elif page == "Data Entry":
    st.title("Operational Data Entry")
    st.caption("Enter routine production, quality and waste observations into the local SQL database.")
    tab1,tab2=st.tabs(["Production & Quality Entry","Waste Entry"])
    with tab1:
        with st.form("prod_form",clear_on_submit=True):
            c1,c2,c3=st.columns(3)
            d=c1.date_input("Record date",date.today(),key="pd")
            site=c2.text_input("Site / branch")
            dept=c3.text_input("Department")
            product=c1.text_input("Product / service")
            produced=c2.number_input("Units processed / produced",min_value=0.0,step=1.0)
            good=c3.number_input("Good units / completed transactions",min_value=0.0,step=1.0)
            defects=c1.number_input("Defects / errors",min_value=0.0,step=1.0)
            downtime=c2.number_input("Downtime (hours)",min_value=0.0,step=0.25)
            notes=c3.text_input("Notes")
            if st.form_submit_button("Save production record"):
                with conn() as db:
                    db.execute("""INSERT INTO production_records
                    (record_date,site,department,product,units_produced,good_units,defects,downtime_hours,notes)
                    VALUES (?,?,?,?,?,?,?,?,?)""",(str(d),site,dept,product,produced,good,defects,downtime,notes))
                st.success("Production record saved to the WAMRA SQL database.")
    with tab2:
        with st.form("waste_form",clear_on_submit=True):
            c1,c2,c3=st.columns(3)
            d2=c1.date_input("Waste date",date.today(),key="wd")
            site2=c2.text_input("Site / branch",key="ws")
            dept2=c3.text_input("Department",key="wdept")
            process=c1.text_input("Process / activity")
            typ=c2.selectbox("Waste category",["Scrap","Defects","Rework","Overproduction","Waiting","Transport","Motion","Inventory","Energy","Water","Other"])
            qty=c3.number_input("Quantity",min_value=0.0,step=0.5)
            unit=c1.selectbox("Unit",["kg","tonnes","units","litres","kWh","hours","BWP","other"])
            unitcost=c2.number_input("Cost per unit (BWP)",min_value=0.0,step=1.0)
            cause=c3.text_input("Suspected cause")
            notes2=st.text_input("Notes")
            if st.form_submit_button("Save waste record"):
                with conn() as db:
                    db.execute("""INSERT INTO waste_records
                    (record_date,site,department,process,waste_type,quantity,unit,unit_cost,cause,notes)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",(str(d2),site2,dept2,process,typ,qty,unit,unitcost,cause,notes2))
                st.success("Waste record saved to the WAMRA SQL database.")
    st.subheader("Recent records")
    st.dataframe(pd.concat([read_table("production_records").tail(5),read_table("waste_records").tail(5)],ignore_index=True,sort=False),use_container_width=True)

elif page == "Waste & Scrap Reduction":
    st.title("Waste & Scrap Reduction")
    st.caption("Track losses, quantify costs, prioritise causes and monitor improvement.")
    if waste.empty:
        st.warning("No waste records yet. Add records under Data Entry.")
    else:
        w=waste.copy()
        w["waste_cost"]=w["quantity"]*w["unit_cost"]
        totalq=w["quantity"].sum(); totalc=w["waste_cost"].sum()
        c1,c2,c3=st.columns(3)
        c1.metric("Recorded waste quantity",f"{totalq:,.2f}")
        c2.metric("Estimated recorded waste cost",f"P{totalc:,.2f}")
        c3.metric("Waste events",f"{len(w):,}")
        st.subheader("Pareto analysis — waste categories")
        pareto=w.groupby("waste_type",as_index=False).agg(quantity=("quantity","sum"),cost=("waste_cost","sum")).sort_values("cost",ascending=False)
        if pareto["cost"].sum()>0:
            pareto["cumulative_pct"]=pareto["cost"].cumsum()/pareto["cost"].sum()*100
            st.plotly_chart(px.bar(pareto,x="waste_type",y="cost",title="Waste cost by category",text_auto=".2s"),use_container_width=True)
            st.dataframe(pareto,use_container_width=True,hide_index=True)
        st.subheader("Waste reduction calculator")
        c1,c2,c3=st.columns(3)
        baseline=c1.number_input("Baseline waste quantity",min_value=0.0,value=float(totalq))
        current=c2.number_input("Current waste quantity",min_value=0.0,value=float(totalq))
        target=c3.number_input("Target waste quantity",min_value=0.0,value=float(totalq*0.8))
        reduction=((baseline-current)/baseline*100) if baseline else 0
        st.metric("Reduction achieved",f"{reduction:.2f}%")
        st.metric("Gap to target",f"{current-target:,.2f} units")
        st.caption("Compare like-for-like periods and use consistent units. This calculator does not adjust for production volume or product mix.")
        st.subheader("Waste records")
        st.dataframe(w,use_container_width=True,hide_index=True)
        st.download_button("Download waste analysis CSV",w.to_csv(index=False).encode(), "wamra_waste_analysis.csv","text/csv")

elif page == "Production & Quality":
    st.title("Production & Quality Analytics")
    if prod.empty:
        st.warning("No production records yet.")
    else:
        p=prod.copy()
        p["quality_yield_pct"]=p.apply(lambda r: r["good_units"]/r["units_produced"]*100 if r["units_produced"] else 0,axis=1)
        p["defect_rate_pct"]=p.apply(lambda r: r["defects"]/r["units_produced"]*100 if r["units_produced"] else 0,axis=1)
        c1,c2,c3=st.columns(3)
        c1.metric("Total throughput",f'{p["units_produced"].sum():,.0f}')
        c2.metric("Weighted good output",f'{p["good_units"].sum():,.0f}')
        c3.metric("Weighted yield",f'{p["good_units"].sum()/p["units_produced"].sum()*100:.2f}%' if p["units_produced"].sum() else "n/a")
        st.plotly_chart(px.line(p.sort_values("record_date"),x="record_date",y=["units_produced","good_units"],markers=True,title="Throughput and good output over time"),use_container_width=True)
        st.plotly_chart(px.bar(p.groupby("department",as_index=False)["defects"].sum(),x="department",y="defects",title="Defects by department"),use_container_width=True)
        st.dataframe(p,use_container_width=True,hide_index=True)
        st.download_button("Download production analysis CSV",p.to_csv(index=False).encode(),"wamra_production_analysis.csv","text/csv")

elif page == "DMAIC Projects":
    st.title("DMAIC Improvement Projects")
    st.caption("Register projects using Define, Measure, Analyse, Improve and Control.")
    with st.expander("Create improvement project",expanded=True):
        with st.form("project_form",clear_on_submit=True):
            name=st.text_input("Project name *")
            c1,c2,c3=st.columns(3)
            client=c1.text_input("Client / organisation")
            site=c2.text_input("Site")
            lead=c3.text_input("Project lead")
            phase=st.selectbox("DMAIC phase",["Define","Measure","Analyse","Improve","Control"])
            problem=st.text_area("Problem statement")
            c1,c2,c3=st.columns(3)
            baseline=c1.number_input("Baseline value",value=0.0)
            target=c2.number_input("Target value",value=0.0)
            unit=c3.text_input("Unit (%, kg, hours, BWP...)")
            c1,c2=st.columns(2)
            start=c1.date_input("Start date",date.today())
            due=c2.date_input("Target completion date",date.today())
            status=st.selectbox("Status",["Open","In progress","On hold","Completed"])
            if st.form_submit_button("Create project"):
                if not name.strip():
                    st.error("Project name is required.")
                else:
                    with conn() as db:
                        db.execute("""INSERT INTO projects(project_name,client,site,project_lead,phase,problem_statement,baseline,target,unit,start_date,due_date,status)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(name,client,site,lead,phase,problem,baseline,target,unit,str(start),str(due),status))
                    st.success("Project created.")
    projects=read_table("projects")
    if not projects.empty:
        st.subheader("Project register")
        st.dataframe(projects,use_container_width=True,hide_index=True)
        project_options={f'{r["id"]} — {r["project_name"]}':int(r["id"]) for _,r in projects.iterrows()}
        selected=st.selectbox("Select project to update",list(project_options))
        pid=project_options[selected]
        selected_row=projects[projects.id==pid].iloc[0]
        with st.form("update_project"):
            phase2=st.selectbox("Update DMAIC phase",["Define","Measure","Analyse","Improve","Control"],index=["Define","Measure","Analyse","Improve","Control"].index(selected_row.phase))
            status2=st.selectbox("Update status",["Open","In progress","On hold","Completed"],index=["Open","In progress","On hold","Completed"].index(selected_row.status))
            if st.form_submit_button("Save project update"):
                with conn() as db:
                    db.execute("UPDATE projects SET phase=?,status=? WHERE id=?",(phase2,status2,pid))
                st.success("Project updated. Refresh the page to see changes.")

elif page == "Action Tracker":
    st.title("Corrective & Improvement Action Tracker")
    projects=read_table("projects")
    if projects.empty:
        st.info("Create a DMAIC project first.")
    else:
        opts={f'{r["id"]} — {r["project_name"]}':int(r["id"]) for _,r in projects.iterrows()}
        with st.form("action_form",clear_on_submit=True):
            chosen=st.selectbox("Linked project",list(opts))
            action=st.text_area("Action required *")
            c1,c2=st.columns(2)
            owner=c1.text_input("Action owner")
            due=c2.date_input("Due date",date.today())
            status=st.selectbox("Status",["Open","In progress","Blocked","Closed"])
            evidence=st.text_input("Evidence / completion notes")
            if st.form_submit_button("Add action"):
                if action.strip():
                    with conn() as db:
                        db.execute("INSERT INTO actions(project_id,action,owner,due_date,status,evidence) VALUES(?,?,?,?,?,?)",
                                   (opts[chosen],action,owner,str(due),status,evidence))
                    st.success("Action added.")
        actions=read_table("actions")
        if not actions.empty:
            st.subheader("Action register")
            st.dataframe(actions.merge(projects[["id","project_name"]],left_on="project_id",right_on="id",how="left",suffixes=("","_project")),use_container_width=True,hide_index=True)

elif page == "Data Import / Export":
    st.title("Data Import & Export")
    st.write("Import structured operational records or export the WAMRA database tables for analysis.")
    uploaded=st.file_uploader("Upload CSV or Excel file for review",type=["csv","xlsx"])
    if uploaded:
        df=pd.read_excel(uploaded) if uploaded.name.endswith("xlsx") else pd.read_csv(uploaded)
        st.write(f"Preview: {len(df)} rows × {len(df.columns)} columns")
        st.dataframe(df.head(100),use_container_width=True)
        st.warning("Preview only: this import does not automatically map unknown columns into the operational tables. Use the dedicated entry screens or ask for a field mapping before importing client records.")
    st.subheader("Export SQL tables as CSV")
    for table in ["production_records","waste_records","projects","actions"]:
        df=read_table(table)
        st.download_button(f"Export {table}.csv",df.to_csv(index=False).encode(),f"{table}.csv","text/csv",key=f"exp_{table}")
    st.subheader("Database backup")
    dbbytes=DB.read_bytes()
    st.download_button("Download complete SQL database backup",dbbytes,"wamra_opx_backup.db","application/octet-stream")

elif page == "SQL Data Workspace":
    st.title("SQL Data Workspace")
    st.caption("Local SQLite database. Query access is read-only from this screen.")
    st.code("Tables: production_records, waste_records, projects, actions",language="text")
    query=st.text_area("SQL SELECT query",value="SELECT * FROM production_records ORDER BY record_date DESC LIMIT 50",height=120)
    if st.button("Run SQL query"):
        if not query.strip().lower().startswith("select"):
            st.error("Only SELECT queries are allowed in this query window.")
        else:
            try:
                result=pd.read_sql_query(query,conn())
                st.dataframe(result,use_container_width=True)
                st.download_button("Download query result",result.to_csv(index=False).encode(),"sql_query_result.csv","text/csv")
            except Exception as e:
                st.error(f"SQL error: {e}")
    st.subheader("Database information")
    st.write(f"Database file: `{DB.name}`")
    st.write(f"Database size: {DB.stat().st_size:,} bytes")

elif page == "Power BI Integration":
    st.title("Power BI Integration")
    st.write("WAMRA OPX stores operational information in SQL and provides clean exports for Microsoft Power BI.")
    st.warning("Power BI Desktop is a separate Microsoft product. It is not embedded in this application and must be installed separately.")
    st.markdown("""
    **Quick connection workflow**
    1. Export the required table CSV files from Data Import / Export.
    2. Open Power BI Desktop.
    3. Choose **Get Data → Text/CSV** and select the exported files.
    4. Load and check data types and relationships.
    5. Add the starter measures from `powerbi/starter_measures.dax`.
    6. Build report pages: Executive Overview, Waste & Scrap, Production & Quality, DMAIC Portfolio and Action Tracking.
    """)
    st.subheader("Export all Power BI datasets")
    for table in ["production_records","waste_records","projects","actions"]:
        df=read_table(table)
        st.download_button(f"Download Power BI dataset — {table}",df.to_csv(index=False).encode(),f"powerbi_{table}.csv","text/csv",key=f"pbi_{table}")
    st.markdown("**Included in package:** Power BI build guide, starter DAX measures and SQL view definitions. A `.pbix` report must be created in Power BI Desktop.")

elif page == "About & Settings":
    st.title("About WAMRA OPX")
    st.markdown("""
    **WAMRA OPX — Operational Excellence & Business Intelligence Platform**

    Designed as a WAMRA starter platform for operational data capture, SQL-backed record keeping,
    KPI monitoring, waste reduction, DMAIC projects and Power BI reporting.

    **Current release:** Local single-computer edition.

    **Database:** SQLite, a relational SQL database stored on this laptop.

    **Future enterprise development:** PostgreSQL or Microsoft SQL Server, user accounts and roles,
    multi-user access, client workspaces, audit trails, scheduled reporting, approved integrations,
    advanced statistical process control, forecasting and governed AI assistance.
    """)
    st.subheader("Data reset")
    st.error("Reset permanently deletes all records in this local WAMRA database. Download a backup first.")
    confirm=st.checkbox("I understand that resetting deletes the local database records.")
    if st.button("Reset database to fresh demo state",disabled=not confirm):
        if DB.exists():
            DB.unlink()
        init_db()
        st.success("Database reset. Refresh the application.")

st.sidebar.divider()
st.sidebar.caption("WAMRA OPX • Local prototype release")
