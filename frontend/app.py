"""PayGuard AI merchant and risk-analyst console (synthetic-data demo)."""
import os
import requests
import pandas as pd
import streamlit as st

API = os.getenv("PAYGUARD_API_URL", "http://127.0.0.1:8000").rstrip("/")
MERCHANT_NAV = ["Dashboard", "Transaction checker", "Fraud alerts", "Analytics", "Reports"]
ADMIN_NAV = ["Settings", "User management"]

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
        token = st.session_state.get("access_token")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = requests.request(method, f"{API}{path}", json=payload, headers=headers, timeout=timeout)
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
    health = api("/api/health", fallback={}) or {}
    st.caption("● API connected" if health.get("status") == "ok" else "○ API unavailable")
    token = st.session_state.get("access_token")
    user = st.session_state.get("user", {})
    if token:
        role = user.get("role", "merchant")
        allowed = list(MERCHANT_NAV)
        if role == "admin": allowed.extend(ADMIN_NAV)
        page = st.radio("Workspace", allowed, label_visibility="collapsed")
        st.divider()
        st.markdown(f"**{user.get('name', 'Workspace user')}**")
        st.caption(f"{user.get('email', '')} · {role.replace('_', ' ').title()}")
        model_label = "Trained models" if health.get("fraud_model_loaded") else "Rules fallback"
        st.caption(f"Prediction engine · {model_label}")
        if st.button("Sign out", width="stretch"):
            api("/api/auth/logout", "POST", fallback={})
            st.session_state.pop("access_token", None)
            st.session_state.pop("user", None)
            st.rerun()
    else:
        page = "Sign in"
    st.divider()
    st.caption("Synthetic demo data · No real payment records")

if not st.session_state.get("access_token"):
    header("Secure workspace", "Welcome to PayGuard AI.", "Sign in to the payment-risk console or create a merchant demo account.")
    signin, signup, reset = st.tabs(["Sign in", "Create merchant account", "Password reset"])
    with signin:
        account_type=st.radio("Login portal",["Merchant","Risk analyst","Administrator"],horizontal=True)
        demo_accounts={"Merchant":("merchant@demo.payguard.local","demo-merchant"),"Risk analyst":("analyst@demo.payguard.local","demo-analyst"),"Administrator":("admin@demo.payguard.local","demo-admin")}
        default_email,default_password=demo_accounts[account_type]
        with st.form("login_form"):
            email = st.text_input("Email", value=default_email,key=f"login_email_{account_type}")
            password = st.text_input("Password", type="password", value=default_password,key=f"login_password_{account_type}")
            submit_login = st.form_submit_button("Sign in", type="primary", width="stretch")
        if submit_login:
            try:
                response = requests.post(f"{API}/api/auth/login", json={"email": email, "password": password}, timeout=8)
                if response.ok:
                    result = response.json()
                    st.session_state.access_token = result["access_token"]
                    st.session_state.user = result["user"]
                    st.rerun()
                else: st.error(response.json().get("detail", "Sign in failed"))
            except requests.RequestException as exc: st.error(f"Could not connect to the API: {exc}")
        st.caption("Demo access: merchant@demo.payguard.local / demo-merchant · analyst@demo.payguard.local / demo-analyst · admin@demo.payguard.local / demo-admin")
    with signup:
        with st.form("register_form"):
            name = st.text_input("Your name")
            new_email = st.text_input("Work email")
            new_password = st.text_input("Password", type="password", help="At least 10 characters")
            submit_signup = st.form_submit_button("Create merchant account", type="primary", width="stretch")
        if submit_signup:
            try:
                response = requests.post(f"{API}/api/auth/register", json={"name": name, "email": new_email, "password": new_password}, timeout=8)
                if response.status_code == 201: st.success("Account created. Sign in with your new credentials.")
                else: st.error(response.json().get("detail", "Registration failed"))
            except requests.RequestException as exc: st.error(f"Could not connect to the API: {exc}")
    with reset:
        st.info("Submit a request for administrator review. After verifying your identity, the administrator can issue a temporary password out-of-band.")
        with st.form("password_reset_request"):
            reset_email=st.text_input("Account email",key="reset_email")
            request_reset=st.form_submit_button("Request password reset",type="primary",width="stretch")
        if request_reset:
            result=api("/api/auth/password-reset/request","POST",{"email":reset_email},fallback=None)
            if result: st.success(result["message"])
        st.caption("This demo has no email delivery. Contact your administrator out-of-band after submitting your request.")
    st.stop()

profile = api("/api/auth/me", fallback=None)
if not profile:
    st.session_state.pop("access_token", None)
    st.session_state.pop("user", None)
    st.warning("Your session expired. Please sign in again.")
    st.stop()

if page == "Dashboard":
    header("Merchant intelligence / 01", "Risk, at a glance.", "Your transaction health, fraud signals, and payment performance in one workspace.")
    stats = api("/api/dashboard-summary", fallback={}) or {}
    cards = st.columns(6)
    metrics = [("Total transactions", f"{stats.get('total_transactions', 0):,}"), ("Successful", f"{stats.get('successful_payments', 0):,}"), ("Failed", f"{stats.get('failed_payments', 0):,}"), ("Fraud count", f"{stats.get('fraud_count', 0):,}"), ("Success rate", f"{stats.get('success_rate', 0):.1f}%"), ("Transaction amount", money(stats.get("total_amount")))]
    for col, (label, value) in zip(cards, metrics): col.metric(label, value)
    st.caption(f"{stats.get('open_alerts', 0)} open fraud alerts · Average transaction {money(stats.get('average_transaction_amount'))}")
    signals=api("/api/monitoring/signals",fallback={}) or {}
    for signal in signals.get("signals",[]):
        st.warning(signal["message"]+f" Current {signal['current_rate']:.1%} vs baseline {signal['baseline_rate']:.1%}.")
    trend=api("/api/fraud-trends",fallback=[]) or []
    methods=api("/api/payment-success-rate",fallback=[]) or []
    chart1,chart2,chart3=st.columns(3)
    with chart1:
        st.subheader("Daily transaction volume")
        if trend: st.bar_chart(pd.DataFrame(trend).set_index("day")[["total_amount"]],color="#76a9fa",height=240)
        else: st.info("Volume trend will appear as transactions are recorded.")
    with chart2:
        st.subheader("Fraud trend")
        if trend: st.line_chart(pd.DataFrame(trend).set_index("day")[["fraud_count"]],color="#ff7b7b",height=240)
        else: st.info("Fraud trend will appear as transactions are recorded.")
    with chart3:
        st.subheader("Success by payment method")
        if methods: st.bar_chart(pd.DataFrame(methods).set_index("payment_method")[["success_rate"]],color="#61e3bd",height=240)
        else: st.info("No channel performance data available.")
    col1, col2 = st.columns([1.4, 1])
    with col1:
        st.subheader("Latest activity")
        rows = api("/api/transactions?limit=8", fallback=[]) or []
        if rows:
            view = pd.DataFrame(rows)
            keep = [c for c in ["transaction_id", "transaction_amount", "payment_method", "transaction_status", "location", "created_at"] if c in view]
            view = view[keep].rename(columns={"transaction_id":"Transaction", "transaction_amount":"Amount ₹", "payment_method":"Method", "transaction_status":"Status", "location":"Location", "created_at":"Created"})
            st.dataframe(view, width="stretch", hide_index=True)
        else: st.info("No transactions yet.")
    with col2:
        st.subheader("Failure reasons")
        reasons = api("/api/failure-reasons", fallback=[]) or []
        if reasons: st.bar_chart(pd.DataFrame(reasons).set_index("reason")[["count"]], color="#f2b961")
        else: st.info("No payment failures recorded.")

    st.divider()
    st.subheader("Transaction activity")
    f1,f2,f3=st.columns([1,1,1.5])
    status=f1.selectbox("Payment status",["All","successful","failed","pending"])
    method=f2.selectbox("Payment method",["All","UPI","Card","Wallet","Net Banking"])
    query=f3.text_input("Search transaction, user, or location")
    params=[]
    if status!="All": params.append("status="+status)
    if method!="All": params.append("payment_method="+requests.utils.quote(method))
    if query: params.append("search="+requests.utils.quote(query))
    path="/api/transactions?limit=500"+("&"+"&".join(params) if params else "")
    rows=api(path,fallback=[]) or []
    st.caption(f"{len(rows)} matching transactions · latest 500")
    if rows:
        frame=pd.DataFrame(rows)
        st.dataframe(frame,width="stretch",hide_index=True)
        st.download_button("Export filtered transactions",frame.to_csv(index=False),"payguard_transactions_filtered.csv","text/csv")
        selected=st.selectbox("Inspect transaction",frame.transaction_id.tolist())
        if st.button("Load transaction details"):
            st.json(api(f"/api/transactions/{selected}",fallback={}) or {})
    else: st.info("No transactions match the selected filters.")

elif page == "Transaction checker":
    header("Decision support / 03", "Check a transaction.", "Score a simulated payment, review contributing signals, and get a human-review recommendation.")
    left, right = st.columns([1.1, .9])
    with left:
        with st.form("risk_check"):
            st.markdown("**Payment details**")
            amount=st.number_input("Transaction amount (₹)",min_value=1.0,max_value=10_000_000.0,value=2500.0,step=500.0)
            method=st.selectbox("Payment method",["UPI","Card","Wallet","Net Banking"])
            device=st.selectbox("Device type",["Android","iOS","Desktop"])
            location=st.selectbox("Location",["Delhi","Mumbai","Bengaluru","Hyderabad","Other"])
            c1,c2,c3=st.columns(3)
            failures=c1.number_input("Previous failed attempts",0,50,0)
            previous_count=c2.number_input("Previous transactions",0,500,20)
            hour=c3.slider("Transaction hour",0,23,13)
            c3,c4=st.columns(2)
            new_device=c3.checkbox("New device")
            new_location=c4.checkbox("Unusual location")
            ip_risk=st.slider("IP risk signal",0.0,1.0,.08,.01)
            v1,v2,v3=st.columns(3)
            velocity=v1.number_input("Transactions / 10 min",0,100,0)
            amount_ratio=v2.number_input("Amount vs usual ×",0.0,100.0,1.0,.5)
            linked_accounts=v3.number_input("Accounts using device",1,100,1)
            international=st.checkbox("International transaction")
            submitted=st.form_submit_button("Analyze payment",type="primary",width="stretch")
    with right:
        st.markdown("#### How to read the result")
        st.markdown("**Low** · Allow — no strong risk indicators.  \n**Medium** · Temporarily hold — verify before proceeding.  \n**High** · Manual review — escalate to a risk analyst.")
        st.info("A risk score is decision support, not proof of fraud. This demo does not block payments.")
    if submitted:
        payload={"transaction_amount":amount,"payment_method":method,"device_type":device,"operating_system":device,"location":location,"previous_failed_count":failures,"previous_transaction_count":previous_count,"transaction_hour":hour,"is_new_device":new_device,"is_new_location":new_location,"ip_risk_score":ip_risk,"is_international":international,"transactions_in_last_10_minutes":velocity,"amount_deviation_ratio":amount_ratio,"device_account_count":linked_accounts}
        result=api("/api/predict-fraud","POST",payload,fallback=None,timeout=30)
        success=api("/api/predict-payment-status","POST",payload,fallback=None,timeout=30)
        anomaly=api("/api/detect-anomaly","POST",payload,fallback=None,timeout=30)
        if result:
            st.divider()
            scorecol, riskcol, actioncol, successcol=st.columns(4)
            scorecol.metric("Model fraud probability",f"{result['fraud_probability']:.1%}")
            riskcol.markdown("**Risk level**<br>"+badge_risk(result["risk_level"]),unsafe_allow_html=True)
            actioncol.metric("Recommended action",result["recommended_action"])
            successcol.metric("Predicted payment status",success["predicted_status"].title() if success else "Unavailable")
            st.caption(f"Payment outcome likelihood · success {success['success_probability']:.1%} / failed {success['failure_probability']:.1%} / pending {success['pending_probability']:.1%}" if success else "Payment status prediction unavailable")
            st.markdown("#### Why this was flagged")
            st.write(" · ".join(result["reasons"]))
            st.caption(f"Composite risk score {result['risk_score']:.1%} · Anomaly score {anomaly['anomaly_score']:.2f} · Prediction engine {result['model_version']} · Transaction {result['transaction_id']}")
            st.success("Saved to the transaction explorer" if result.get("transaction_id") else "Analysis complete")

elif page == "Fraud alerts":
    header("Monitoring / 04", "Fraud alerts.", "Review flagged payment activity and follow investigation status.")
    status=st.selectbox("Alert status",["All","open","reviewing","resolved","false_positive"])
    alerts=api("/api/alerts"+("" if status=="All" else "?status="+status),fallback=[]) or []
    if not alerts: st.success("No alerts match this view.")
    else:
        alert_rows=[{"Transaction ID":a.get("transaction_id"),"User ID":a.get("user_id"),"Amount":a.get("transaction_amount"),"Risk level":a.get("risk_level") or "Unknown","Date and time":a.get("prediction_created_at") or a.get("created_at"),"Alert status":a.get("alert_status")} for a in alerts]
        st.caption(f"{len(alerts)} alerts")
        st.dataframe(pd.DataFrame(alert_rows),width="stretch",hide_index=True)
        for alert in alerts:
            title=f"{alert.get('transaction_id') or 'Monitoring alert'} · {alert.get('risk_level') or 'Risk review'} · {alert['alert_status']}"
            with st.expander(title):
                c1,c2,c3=st.columns(3)
                c1.metric("Amount",money(alert.get("transaction_amount")))
                c2.write(f"**User ID**\n\n{alert.get('user_id') or '—'}")
                c3.write(f"**Date and time**\n\n{alert.get('prediction_created_at') or alert.get('created_at') or '—'}")
                tx_id=alert.get("transaction_id")
                detail=api(f"/api/transactions/{tx_id}",fallback={}) or {} if tx_id else {}
                predictions=detail.get("predictions",[])
                if predictions:
                    prediction=predictions[0]
                    st.write(f"Composite risk **{float(prediction.get('risk_score', prediction['fraud_probability'])):.1%}** · model probability {float(prediction['fraud_probability']):.1%} · {prediction['risk_level']} · {prediction['recommended_action']}")
                    if profile.get("role") in {"risk_analyst","admin"}:
                        with st.form(f"review_{alert['alert_id']}"):
                            new_status=st.selectbox("Update status",["reviewing","resolved","false_positive"],key=f"status_{alert['alert_id']}")
                            reviewer=st.text_input("Analyst name",value=profile.get("name","Risk analyst"),key=f"analyst_{alert['alert_id']}")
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
        if locations: st.bar_chart(pd.DataFrame(locations).set_index("location")[["fraud_rate"]],color="#fa8181")
        else: st.info("No location data.")
    st.divider()
    trend=api("/api/fraud-trends",fallback=[]) or []
    volume_col,fraud_col=st.columns(2)
    with volume_col:
        st.subheader("Daily transaction volume")
        if trend: st.bar_chart(pd.DataFrame(trend).set_index("day")[["total_amount"]],color="#76a9fa")
        else: st.info("No daily volume data.")
    with fraud_col:
        st.subheader("Fraud trend")
        if trend: st.line_chart(pd.DataFrame(trend).set_index("day")[["fraud_count"]],color="#ff7b7b")
        else: st.info("No fraud trend data.")

elif page == "Reports":
    header("Exports / 06", "Reports & downloads.", "Export the synthetic demo records and analyst alert queue for offline review.")
    c1,c2=st.columns(2)
    transactions=api("/api/transactions?limit=1000",fallback=[]) or []
    alerts=api("/api/alerts",fallback=[]) or []
    with c1:
        st.markdown("#### Transaction report")
        st.caption(f"Up to 1,000 latest transactions · {len(transactions)} rows")
        transaction_frame=pd.DataFrame(transactions) if transactions else pd.DataFrame(columns=["transaction_id","transaction_amount","payment_method","transaction_status","created_at"])
        st.download_button("Download transactions CSV",transaction_frame.to_csv(index=False),"payguard_transactions.csv","text/csv",width="stretch")
    with c2:
        st.markdown("#### Fraud alert report")
        st.caption(f"All alert states · {len(alerts)} alerts")
        alert_frame=pd.DataFrame(alerts) if alerts else pd.DataFrame(columns=["alert_id","transaction_id","user_id","transaction_amount","risk_level","created_at","alert_status"])
        st.download_button("Download alerts CSV",alert_frame.to_csv(index=False),"payguard_alerts.csv","text/csv",width="stretch")
    pdf = api("/api/reports/summary.pdf", fallback=None, timeout=20)
    if isinstance(pdf, bytes): st.download_button("Download merchant summary PDF",pdf,"payguard_summary.pdf","application/pdf")
    st.caption("Reports contain simulated educational records only.")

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
    st.warning("The demo accounts and local secret are for development only. Set PAYGUARD_SECRET_KEY before deployment; do not connect live payment data.")
    st.divider()
    st.markdown("#### Model registry")
    models=api("/api/admin/models",fallback=[]) or []
    model_cols=st.columns(3)
    for col,model in zip(model_cols,models):
        col.metric(f"{model['model_name'].title()} model", "Trained" if model["trained"] else "Fallback")
        if model["updated_at"]: col.caption(f"Updated {model['updated_at'][:10]} · {model['size_bytes']:,} bytes")
    with st.form("train_model"):
        chosen_model=st.selectbox("Model to train",["fraud","success","anomaly"],format_func=lambda value:{"fraud":"Fraud classifier","success":"Payment-success predictor","anomaly":"Isolation Forest"}[value])
        row_count=st.select_slider("Synthetic training rows",options=[1000,5000,10000,20000,35000,50000],value=20000)
        train_now=st.form_submit_button("Start model training",type="primary")
    if train_now:
        job=api("/api/admin/models/train","POST",{"model_name":chosen_model,"records":row_count},fallback=None,timeout=20)
        if job: st.success(f"Training queued · job {job['job_id']}")
    jobs=api("/api/admin/models/jobs",fallback=[]) or []
    if jobs: st.dataframe(pd.DataFrame(jobs),width="stretch",hide_index=True)

elif page == "User management":
    header("Administration / 08", "Workspace access.", "Create demo users, manage account availability, and assign merchant or analyst roles.")
    users = api("/api/users", fallback=[]) or []
    if users:
        display = pd.DataFrame(users).rename(columns={"user_id":"ID", "name":"Name", "email":"Email", "role":"Role", "is_active":"Active", "created_at":"Created"})
        st.dataframe(display, width="stretch", hide_index=True)
    with st.expander("Create a workspace user", expanded=False):
        with st.form("create_user"):
            full_name = st.text_input("Full name")
            user_email = st.text_input("Email")
            user_password = st.text_input("Temporary password (10+ characters)", type="password")
            user_role = st.selectbox("Role", ["merchant", "risk_analyst", "admin"])
            create = st.form_submit_button("Create user", type="primary")
        if create:
            result = api("/api/users", "POST", {"name":full_name,"email":user_email,"password":user_password,"role":user_role}, fallback=None)
            if result: st.success(f"Created {result['email']} as {result['role']}."); st.rerun()
    if users:
        selected_user = st.selectbox("Account to update", users, format_func=lambda user: f"{user['name']} · {user['email']} · {'active' if user['is_active'] else 'disabled'}")
        if selected_user["user_id"] != st.session_state.user["user_id"]:
            target_active = not bool(selected_user["is_active"])
            action_label = "Reactivate account" if target_active else "Disable account"
            if st.button(action_label):
                updated = api(f"/api/users/{selected_user['user_id']}", "PATCH", {"is_active":target_active}, fallback=None)
                if updated: st.success("Account status updated."); st.rerun()
    st.divider()
    st.markdown("#### Password reset requests")
    reset_requests=api("/api/admin/password-reset-requests",fallback=[]) or []
    if reset_requests:
        st.dataframe(pd.DataFrame(reset_requests),width="stretch",hide_index=True)
        pending=[item for item in reset_requests if item["status"]=="pending" and item.get("name")]
        if pending:
            selected_reset=st.selectbox("Pending request",pending,format_func=lambda item:f"{item['email']} · request #{item['reset_id']}")
            with st.form("resolve_reset"):
                temporary_password=st.text_input("Temporary password for account holder",type="password",help="Use a unique 10+ character temporary password, then share it with the verified user out-of-band.")
                resolve=st.form_submit_button("Reset password")
            if resolve:
                result=api(f"/api/admin/password-reset-requests/{selected_reset['reset_id']}/resolve","POST",{"temporary_password":temporary_password},fallback=None)
                if result: st.success("Password reset. Share the temporary password with the verified user through a trusted channel."); st.rerun()
    else: st.caption("No reset requests.")
