"""Streamlit merchant dashboard for the local PayGuard AI API."""
import os
import requests
import pandas as pd
import streamlit as st

API = os.getenv("PAYGUARD_API_URL", "http://127.0.0.1:8000")
st.set_page_config(page_title="PayGuard AI", page_icon="🛡️", layout="wide")
st.title("🛡️ PayGuard AI")
st.caption("Payment risk monitoring · Synthetic educational demo — not affiliated with Paytm")
def get(path, fallback=None):
    try: return requests.get(f"{API}{path}", timeout=3).json()
    except requests.RequestException: return fallback
summary=get("/api/dashboard-summary", {})
if not summary: st.warning("API unavailable. Start it with: uvicorn backend.main:app --host 0.0.0.0 --port 8000")
cols=st.columns(5)
for col, label, value in zip(cols,["Transactions","Volume","Success rate","Fraud events","Open alerts"],[summary.get("total_transactions",0),f"₹{summary.get('total_amount',0):,.0f}",f"{summary.get('success_rate',0)}%",summary.get("fraud_count",0),summary.get("open_alerts",0)]): col.metric(label,value)
tab1,tab2,tab3=st.tabs(["Overview","Transaction checker","Alerts"])
with tab1:
    st.subheader("Fraud trend")
    trends=get("/api/fraud-trends",[])
    if trends:
        trend_frame=pd.DataFrame(trends).set_index("day")[["fraud_count","transactions"]]
        st.line_chart(trend_frame)
    left,right=st.columns(2)
    with left:
        st.subheader("Payment success by method"); data=get("/api/payment-success-rate",[])
        if data: st.bar_chart(pd.DataFrame(data).set_index("payment_method")["success_rate"])
    with right:
        st.subheader("Top failure reasons"); data=get("/api/failure-reasons",[])
        if data: st.bar_chart(pd.DataFrame(data).set_index("reason")["count"])
    st.subheader("Recent transactions"); data=get("/api/transactions?limit=50",[])
    if data: st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    try:
        report=requests.get(f"{API}/api/reports/transactions.csv",timeout=10)
        if report.ok: st.download_button("Download transaction CSV report",report.content,"payguard_transactions.csv","text/csv")
    except requests.RequestException: pass
with tab2:
    with st.form("check"):
        a,b,c=st.columns(3)
        amount=a.number_input("Amount (₹)",min_value=1.0,value=1200.0); method=b.selectbox("Payment method",["UPI","Card","Wallet","Net Banking"]); device=c.selectbox("Device",["Android","iOS","Desktop"])
        location=a.selectbox("Location",["Delhi","Mumbai","Bengaluru","Hyderabad","Other"]); failures=b.number_input("Previous failures",0,20,0); hour=c.slider("Transaction hour",0,23,12)
        new_device=a.checkbox("New device"); new_location=b.checkbox("Unusual location"); ip_risk=c.slider("IP risk score",0.0,1.0,0.05)
        submitted=st.form_submit_button("Analyze transaction", type="primary")
    if submitted:
        payload={"transaction_amount":amount,"payment_method":method,"device_type":device,"operating_system":device,"location":location,"previous_failed_count":failures,"transaction_hour":hour,"is_new_device":new_device,"is_new_location":new_location,"ip_risk_score":ip_risk}
        try:
            result=requests.post(f"{API}/api/predict-fraud",json=payload,timeout=20).json()
            st.metric("Fraud probability",f"{result['fraud_probability']:.1%}"); st.write(f"**Risk:** {result['risk_level']} · **Recommended action:** {result['recommended_action']}"); st.write("**Signals:** " + " · ".join(result["reasons"]))
        except requests.RequestException as error: st.error(f"Prediction API request failed: {error}")
with tab3:
    data=get("/api/alerts",[])
    if data:
        st.dataframe(pd.DataFrame(data),use_container_width=True,hide_index=True)
        choices={f"#{item['alert_id']} · {item['transaction_id']} · {item['alert_status']}":item["alert_id"] for item in data}
        selected=st.selectbox("Select alert to review",list(choices))
        with st.form("review_alert"):
            status=st.selectbox("Review status",["reviewing","resolved","false_positive"])
            reviewer=st.text_input("Reviewer",value="Risk analyst")
            comment=st.text_input("Review comment")
            submit=st.form_submit_button("Save review")
        if submit:
            try:
                response=requests.patch(f"{API}/api/alerts/{choices[selected]}",json={"alert_status":status,"reviewed_by":reviewer,"review_comment":comment},timeout=5)
                if response.ok: st.success("Alert review saved."); st.rerun()
                else: st.error(response.text)
            except requests.RequestException as error: st.error(f"Could not update alert: {error}")
        st.download_button("Download alert report (CSV)",pd.DataFrame(data).to_csv(index=False),"payguard_alerts.csv","text/csv")
    else: st.info("No alerts yet. High-risk checks appear here for analyst review.")
