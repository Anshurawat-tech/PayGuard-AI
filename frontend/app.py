"""PayGuard AI merchant and risk-analyst console (synthetic-data demo)."""
import os
from datetime import date, timedelta
import requests
import pandas as pd
import streamlit as st

API = os.getenv("PAYGUARD_API_URL", "http://127.0.0.1:8000").rstrip("/")
NAV = ["Overview", "Transactions", "Risk checker", "Fraud desk", "Analytics", "Reports", "Settings"]

st.set_page_config(page_title="PayGuard AI · Risk Console", page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
:root{--ink:#eaf0f5;--muted:#8594a4;--line:#24313d;--panel:#111c27;--accent:#61e3bd;--bg:#09121b}
.stApp{background:radial-gradient(ellipse at 75% -12%,#163345 0,transparent 40%),var(--bg);color:var(--ink);font-family:'Manrope',sans-serif}
[data-testid="stSidebar"]{background:#0b151f;border-right:1px solid var(--line)}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:#9eacba}
h1,h2,h3{letter-spacing:-.04em!important;color:#eef5f8!important}
.eyebrow{font-family:'DM Mono',monospace;color:var(--accent);font-size:.72rem;letter-spacing:.12em;text-transform:uppercase}
.hero{padding:1.55rem 1.8rem;border:1px solid #29414f;border-radius:18px;background:linear-gradient(115deg,rgba(19,51,62,.78),rgba(17,28,39,.94));margin-bottom:1.15rem}
.hero h1{font-size:2.15rem;margin:.25rem 0}.hero p{color:#aab8c4;margin:0}
[data-testid="stMetric"]{background:linear-gradient(145deg,#142331,#101a24);padding:16px 18px;border:1px solid #263744;border-radius:14px}
[data-testid="stMetricLabel"]{color:#9eacba!important}[data-testid="stMetricValue"]{color:#f2f7fa!important}
[data-testid="stForm"]{border:1px solid #283947;border-radius:16px;background:#101b26;padding:18px}
.stButton>button[kind="primary"],.stFormSubmitButton>button{background:#54d7b0;color:#05241d;border:0;font-weight:800;border-radius:9px}
.stButton>button{border-radius:9px}
[data-testid="stDataFrame"]{border:1px solid #283947;border-radius:12px;overflow:hidden}
hr{border-color:#263744!important}
small,.muted{color:#8594a4}
</style>
""", unsafe_allow_html=True)


def api(path, method="GET", payload=None, fallback=None, timeout=8):
    try:
        response = requests.request(method, f"{API}{path}", json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json() if "application/json" in response.headers.get("content-type", "") else response.content
    except requests.RequestException as exc:
        st.error(f"API request failed: {exc}")
        return fallback


def money(value):
    return f"₹{float(value or 0):,.0f}"


def header(eyebrow, title, subtitle):
    st.markdown(f'<div class="hero"><div class="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def badge_risk(level):
    colors = {"High": "#ff7878", "Medium": "#ffc766", "Low": "#61e3bd"}
    return f"<span style='color:{colors.get(level, '#aab8c4')};font-weight:800'>{level}</span>"


with st.sidebar:
    st.markdown('<div style="font-size:1.35rem;font-weight:800;color:#f2f7fa">🛡️ PayGuard <span style="color:#61e3bd">AI</span></div>', unsafe_allow_html=True)
    st.caption("PAYMENT RISK INTELLIGENCE")
    page = st.radio("Workspace", NAV, label_visibility="collapsed")
    st.divider()
    st.markdown("**Demo workspace**")
    st.caption("Northstar Retail · Risk analyst")
    health = api("/api/health", fallback={}) or {}
    st.caption("● API connected" if health.get("status") == "ok" else "○ API unavailable")
    if health.get("status") == "ok":
        model_label = "Trained models" if health.get("fraud_model_loaded") else "Rules fallback"
        st.caption(f"Prediction engine · {model_label}")
    st.divider()
    st.caption("Synthetic demo data · No real payment records")

if page == "Overview":
    header("Merchant intelligence / 01", "Risk, at a glance.", "Your transaction health, fraud signals, and payment performance in one workspace.")
    stats = api("/api/dashboard-summary", fallback={}) or {}
    cards = st.columns(5)
    metrics = [("Transactions", f"{stats.get('total_transactions', 0):,}"), ("Payment volume", money(stats.get("total_amount"))), ("Success rate", f"{stats.get('success_rate', 0):.1f}%"), ("Fraud events", f"{stats.get('fraud_count', 0):,}"), ("Open alerts", f"{stats.get('open_alerts', 0):,}")]
    for col, (label, value) in zip(cards, metrics): col.metric(label, value)
    left, right = st.columns([1.5, 1])
    with left:
        st.subheader("Fraud activity")
        trend = api("/api/fraud-trends", fallback=[]) or []
        if trend:
            frame = pd.DataFrame(trend).set_index("day")[["fraud_count", "transactions"]]
            st.area_chart(frame, color=["#ff7b7b", "#42bfa0"], height=260)
        else: st.info("Trend data will appear after transactions are recorded.")
    with right:
        st.subheader("Payment methods")
        methods = api("/api/payment-success-rate", fallback=[]) or []
        if methods:
            frame = pd.DataFrame(methods).set_index("payment_method")[["success_rate"]]
            st.bar_chart(frame, color="#61e3bd", height=260)
        else: st.info("No channel performance data available.")
    col1, col2 = st.columns([1.4, 1])
    with col1:
        st.subheader("Latest activity")
        rows = api("/api/transactions?limit=8", fallback=[]) or []
        if rows:
            view = pd.DataFrame(rows)
            keep = [c for c in ["transaction_id", "transaction_amount", "payment_method", "transaction_status", "location", "created_at"] if c in view]
            view = view[keep].rename(columns={"transaction_id":"Transaction", "transaction_amount":"Amount ₹", "payment_method":"Method", "transaction_status":"Status", "location":"Location", "created_at":"Created"})
            st.dataframe(view, use_container_width=True, hide_index=True)
        else: st.info("No transactions yet.")
    with col2:
        st.subheader("Failure reasons")
        reasons = api("/api/failure-reasons", fallback=[]) or []
        if reasons: st.bar_chart(pd.DataFrame(reasons).set_index("reason")[["count"]], color="#f2b961")
        else: st.info("No payment failures recorded.")

elif page == "Transactions":
    header("Payments / 02", "Transaction explorer.", "Search, filter, and inspect transaction activity across the demo merchant account.")
    f1, f2, f3 = st.columns([1, 1, 1.5])
    status = f1.selectbox("Payment status", ["All", "successful", "failed", "pending"])
    method = f2.selectbox("Payment method", ["All", "UPI", "Card", "Wallet", "Net Banking"])
    query = f3.text_input("Search transaction, user, or location")
    params=[]
    if status != "All": params.append("status="+status)
    if method != "All": params.append("payment_method="+method.replace(" ","%20"))
    if query: params.append("search="+requests.utils.quote(query))
    path="/api/transactions?limit=500" + ("&"+"&".join(params) if params else "")
    rows=api(path,fallback=[]) or []
    st.caption(f"{len(rows)} matching transactions · Showing latest 500")
    if rows:
        frame=pd.DataFrame(rows)
        st.dataframe(frame,use_container_width=True,hide_index=True)
        st.download_button("Export filtered transactions",frame.to_csv(index=False),"payguard_transactions_filtered.csv","text/csv")
        selected=st.selectbox("Inspect transaction",frame.transaction_id.tolist())
        if st.button("Load transaction details"):
            detail=api(f"/api/transactions/{selected}",fallback={}) or {}
            st.json(detail)
    else: st.info("No transactions match the selected filters.")

elif page == "Risk checker":
    header("Decision support / 03", "Check a transaction.", "Score a simulated payment, review contributing signals, and get a human-review recommendation.")
    left, right = st.columns([1.1, .9])
    with left:
        with st.form("risk_check"):
            st.markdown("**Payment details**")
            amount=st.number_input("Transaction amount (₹)",min_value=1.0,max_value=10_000_000.0,value=2500.0,step=500.0)
            method=st.selectbox("Payment method",["UPI","Card","Wallet","Net Banking"])
            device=st.selectbox("Device type",["Android","iOS","Desktop"])
            location=st.selectbox("Location",["Delhi","Mumbai","Bengaluru","Hyderabad","Other"])
            c1,c2=st.columns(2)
            failures=c1.number_input("Previous failed attempts",0,50,0)
            hour=c2.slider("Transaction hour",0,23,13)
            c3,c4=st.columns(2)
            new_device=c3.checkbox("New device")
            new_location=c4.checkbox("Unusual location")
            ip_risk=st.slider("IP risk signal",0.0,1.0,.08,.01)
            international=st.checkbox("International transaction")
            submitted=st.form_submit_button("Analyze payment",type="primary",use_container_width=True)
    with right:
        st.markdown("#### How to read the result")
        st.markdown("**Low** · Allow — no strong risk indicators.  \n**Medium** · Temporarily hold — verify before proceeding.  \n**High** · Manual review — escalate to a risk analyst.")
        st.info("A risk score is decision support, not proof of fraud. This demo does not block payments.")
    if submitted:
        payload={"transaction_amount":amount,"payment_method":method,"device_type":device,"operating_system":device,"location":location,"previous_failed_count":failures,"transaction_hour":hour,"is_new_device":new_device,"is_new_location":new_location,"ip_risk_score":ip_risk,"is_international":international}
        result=api("/api/predict-fraud","POST",payload,fallback=None,timeout=30)
        success=api("/api/predict-payment-status","POST",payload,fallback=None,timeout=30)
        anomaly=api("/api/detect-anomaly","POST",payload,fallback=None,timeout=30)
        if result:
            st.divider()
            scorecol, riskcol, actioncol, successcol=st.columns(4)
            scorecol.metric("Fraud probability",f"{result['fraud_probability']:.1%}")
            riskcol.markdown("**Risk level**<br>"+badge_risk(result["risk_level"]),unsafe_allow_html=True)
            actioncol.metric("Recommended action",result["recommended_action"])
            successcol.metric("Payment success likelihood",f"{success['success_probability']:.1%}" if success else "Unavailable")
            st.markdown("#### Why this was flagged")
            st.write(" · ".join(result["reasons"]))
            st.caption(f"Anomaly score {anomaly['anomaly_score']:.2f} · Prediction engine {result['model_version']} · Transaction {result['transaction_id']}")
            st.success("Saved to the transaction explorer" if result.get("transaction_id") else "Analysis complete")

elif page == "Fraud desk":
    header("Analyst workspace / 04", "Fraud alert queue.", "Investigate elevated-risk transactions, record review outcomes, and capture model feedback.")
    status=st.selectbox("Alert queue",["All open and reviewed","open","reviewing","resolved","false_positive"])
    alerts=api("/api/alerts"+("" if status.startswith("All") else "?status="+status),fallback=[]) or []
    if not alerts: st.success("Queue is clear. High-risk checks will be added here for analyst review.")
    else:
        st.caption(f"{len(alerts)} alerts")
        for alert in alerts:
            title=f"#{alert['alert_id']} · {alert['transaction_id']} · {alert['alert_type']} · {alert['alert_status']}"
            with st.expander(title):
                c1,c2,c3=st.columns(3)
                c1.metric("Amount",money(alert.get("transaction_amount")))
                c2.write(f"**User**\n\n{alert.get('user_id') or '—'}")
                c3.write(f"**Location**\n\n{alert.get('location') or '—'}")
                detail=api(f"/api/transactions/{alert['transaction_id']}",fallback={}) or {}
                predictions=detail.get("predictions",[])
                if predictions:
                    prediction=predictions[0]
                    st.write(f"Risk score **{float(prediction['fraud_probability']):.1%}** · {prediction['risk_level']} risk · {prediction['recommended_action']}")
                    with st.form(f"review_{alert['alert_id']}"):
                        new_status=st.selectbox("Update status",["reviewing","resolved","false_positive"],key=f"status_{alert['alert_id']}")
                        reviewer=st.text_input("Analyst name",value="Risk analyst",key=f"analyst_{alert['alert_id']}")
                        comment=st.text_input("Review note",key=f"comment_{alert['alert_id']}")
                        mark_correct=st.checkbox("Model prediction was correct",key=f"correct_{alert['alert_id']}")
                        actual=st.selectbox("Actual outcome",["fraud","legitimate"],key=f"actual_{alert['alert_id']}")
                        if st.form_submit_button("Save investigation"):
                            changed=api(f"/api/alerts/{alert['alert_id']}","PATCH",{"alert_status":new_status,"reviewed_by":reviewer,"review_comment":comment},fallback=None)
                            feedback=api("/api/feedback","POST",{"prediction_id":prediction["prediction_id"],"actual_result":actual,"is_prediction_correct":mark_correct,"feedback_comment":comment},fallback=None)
                            if changed and feedback: st.success("Review and prediction feedback saved."); st.rerun()

elif page == "Analytics":
    header("Performance insights / 05", "Understand the patterns.", "Compare channel performance, failure causes, device quality, and geographic risk.")
    a,b=st.columns(2)
    methods=api("/api/payment-success-rate",fallback=[]) or []
    with a:
        st.subheader("Success rate by payment method")
        if methods: st.bar_chart(pd.DataFrame(methods).set_index("payment_method")[["success_rate"]],color="#61e3bd")
        else: st.info("Not enough channel data.")
    failures=api("/api/failure-reasons",fallback=[]) or []
    with b:
        st.subheader("Payment failure reasons")
        if failures: st.bar_chart(pd.DataFrame(failures).set_index("reason")[["count"]],color="#f2b961")
        else: st.info("No failure reasons available.")
    c,d=st.columns(2)
    devices=api("/api/device-risk",fallback=[]) or []
    with c:
        st.subheader("Failure rate by device")
        if devices: st.bar_chart(pd.DataFrame(devices).set_index("device_type")[["failure_rate"]],color="#76a9fa")
        else: st.info("No device data.")
    locations=api("/api/location-risk",fallback=[]) or []
    with d:
        st.subheader("Location-wise fraud signals")
        if locations: st.bar_chart(pd.DataFrame(locations).set_index("location")[["fraud_count"]],color="#fa8181")
        else: st.info("No location data.")
    st.subheader("Daily fraud trend")
    trend=api("/api/fraud-trends",fallback=[]) or []
    if trend: st.line_chart(pd.DataFrame(trend).set_index("day")[["fraud_count","transactions"]])

elif page == "Reports":
    header("Exports / 06", "Reports & downloads.", "Export the synthetic demo records and analyst alert queue for offline review.")
    c1,c2=st.columns(2)
    transactions=api("/api/transactions?limit=1000",fallback=[]) or []
    alerts=api("/api/alerts",fallback=[]) or []
    with c1:
        st.markdown("#### Transaction report")
        st.caption(f"Up to 1,000 latest transactions · {len(transactions)} rows")
        if transactions: st.download_button("Download transactions CSV",pd.DataFrame(transactions).to_csv(index=False),"payguard_transactions.csv","text/csv",use_container_width=True)
    with c2:
        st.markdown("#### Fraud alert report")
        st.caption(f"All alert states · {len(alerts)} alerts")
        if alerts: st.download_button("Download alerts CSV",pd.DataFrame(alerts).to_csv(index=False),"payguard_alerts.csv","text/csv",use_container_width=True)
    st.info("Reports contain simulated educational records only. PDF report generation is not included in this MVP.")

elif page == "Settings":
    header("Configuration / 07", "Risk policy settings.", "Set the risk bands that guide recommendations. Changes affect subsequent fraud checks.")
    current=api("/api/settings/risk-thresholds",fallback={"medium_threshold":.31,"high_threshold":.71}) or {}
    st.markdown("#### Risk score bands")
    with st.form("risk_thresholds"):
        medium=st.slider("Medium-risk threshold",0.0,0.99,float(current.get("medium_threshold",.31)),.01,help="Scores at or above this threshold are medium risk unless they meet the high threshold.")
        high=st.slider("High-risk threshold",0.01,1.0,float(current.get("high_threshold",.71)),.01,help="Scores at or above this threshold are high risk and create a review alert.")
        saved=st.form_submit_button("Save risk policy",type="primary")
    if saved:
        result=api("/api/settings/risk-thresholds","PUT",{"medium_threshold":medium,"high_threshold":high},fallback=None)
        if result: st.success("Risk thresholds updated.")
    if medium >= high: st.warning("The medium threshold must be lower than the high threshold.")
    st.divider()
    feedback=api("/api/feedback/summary",fallback={}) or {}
    st.markdown("#### Model feedback")
    c1,c2,c3=st.columns(3)
    c1.metric("Reviewed predictions",feedback.get("reviewed_predictions",0))
    c2.metric("Marked correct",feedback.get("correct_predictions",0))
    c3.metric("Analyst agreement",f"{feedback['accuracy_percent']:.1f}%" if feedback.get("accuracy_percent") is not None else "Not rated")
    st.divider()
    st.markdown("#### Demo environment")
    st.write("Prediction model:","Trained Random Forest" if health.get("fraud_model_loaded") else "Interpretable rule fallback")
    st.write("Data source: synthetic transactions · Storage: local SQLite")
    st.warning("Authentication, access control, and production security are not implemented. Do not connect live payment data.")
