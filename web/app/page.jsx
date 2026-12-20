'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';

const API_DEFAULT = process.env.NEXT_PUBLIC_API_URL || '';
const MERCHANT_PAGES = ['Dashboard', 'Transaction checker', 'Fraud alerts', 'Analytics', 'Reports'];
const PAYMENT_METHODS = ['UPI', 'Card', 'Wallet', 'Net Banking'];
const DEVICES = ['Android', 'iOS', 'Desktop'];

function currency(value) {
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value || 0));
}
function percent(value) { return `${(Number(value || 0) * 100).toFixed(1)}%`; }
function dateTime(value) { return value ? new Date(value).toLocaleString() : '—'; }
function badgeClass(value) { return `badge ${String(value || '').toLowerCase()}`; }

export default function Home() {
  const [apiBase, setApiBase] = useState(API_DEFAULT.replace(/\/$/, ''));
  const [apiDraft, setApiDraft] = useState(API_DEFAULT);
  const [token, setToken] = useState('');
  const [user, setUser] = useState(null);
  const [page, setPage] = useState('Dashboard');
  const [health, setHealth] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [authMode, setAuthMode] = useState('login');
  const [loginRole, setLoginRole] = useState('Merchant');
  const [email, setEmail] = useState('merchant@demo.payguard.local');
  const [password, setPassword] = useState('demo-merchant');
  const [registerName, setRegisterName] = useState('');
  const [registerEmail, setRegisterEmail] = useState('');
  const [registerPassword, setRegisterPassword] = useState('');
  const [resetEmail, setResetEmail] = useState('');
  const [stats, setStats] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [trends, setTrends] = useState([]);
  const [methods, setMethods] = useState([]);
  const [failureReasons, setFailureReasons] = useState([]);
  const [deviceRisk, setDeviceRisk] = useState([]);
  const [locationRisk, setLocationRisk] = useState([]);
  const [signals, setSignals] = useState([]);
  const [thresholds, setThresholds] = useState({ medium_threshold: 0.31, high_threshold: 0.71 });
  const [feedback, setFeedback] = useState(null);
  const [models, setModels] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [users, setUsers] = useState([]);
  const [resetRequests, setResetRequests] = useState([]);
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [methodFilter, setMethodFilter] = useState('All');
  const [checkForm, setCheckForm] = useState({ transaction_amount: 2500, payment_method: 'UPI', device_type: 'Android', location: 'Delhi', previous_failed_count: 0, previous_transaction_count: 20, transaction_hour: 13, is_new_device: false, is_new_location: false, ip_risk_score: 0.08, transactions_in_last_10_minutes: 0, amount_deviation_ratio: 1, device_account_count: 1, is_international: false });
  const [prediction, setPrediction] = useState(null);
  const [paymentPrediction, setPaymentPrediction] = useState(null);
  const [anomalyPrediction, setAnomalyPrediction] = useState(null);

  useEffect(() => {
    const storedApi = localStorage.getItem('payguard_api_url');
    const storedToken = localStorage.getItem('payguard_access_token');
    const storedUser = localStorage.getItem('payguard_user');
    if (storedApi && !API_DEFAULT) { setApiBase(storedApi); setApiDraft(storedApi); }
    if (storedToken) setToken(storedToken);
    if (storedUser) { try { setUser(JSON.parse(storedUser)); } catch { localStorage.removeItem('payguard_user'); } }
  }, []);

  const api = useCallback(async (path, options = {}) => {
    if (!apiBase) throw new Error('Configure the Render API URL first.');
    const headers = { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.headers || {}) };
    const response = await fetch(`${apiBase}${path}`, { ...options, headers, cache: 'no-store' });
    const contentType = response.headers.get('content-type') || '';
    if (!response.ok) {
      const detail = contentType.includes('application/json') ? (await response.json()).detail : await response.text();
      throw new Error(detail || `Request failed (${response.status})`);
    }
    return contentType.includes('application/json') ? response.json() : response;
  }, [apiBase, token]);

  const refresh = useCallback(async () => {
    if (!apiBase) return;
    try {
      const h = await api('/api/health'); setHealth(h);
      if (!token) return;
      const [summary, txs, alertsData, trendData, methodData, reasons, devices, locations, monitor] = await Promise.all([
        api('/api/dashboard-summary'), api('/api/transactions?limit=500'), api('/api/alerts'), api('/api/fraud-trends'), api('/api/payment-success-rate'), api('/api/failure-reasons'), api('/api/device-risk'), api('/api/location-risk'), api('/api/monitoring/signals'),
      ]);
      setStats(summary); setTransactions(txs); setAlerts(alertsData); setTrends(trendData); setMethods(methodData); setFailureReasons(reasons); setDeviceRisk(devices); setLocationRisk(locations); setSignals(monitor.signals || []);
      if (user?.role === 'admin') {
        const [riskThresholds, feedbackSummary, modelList, modelJobs, userList, requests] = await Promise.all([
          api('/api/settings/risk-thresholds'), api('/api/feedback/summary'), api('/api/admin/models'), api('/api/admin/models/jobs'), api('/api/users'), api('/api/admin/password-reset-requests'),
        ]);
        setThresholds(riskThresholds); setFeedback(feedbackSummary); setModels(modelList); setJobs(modelJobs); setUsers(userList); setResetRequests(requests);
      }
      setError('');
    } catch (e) {
      if (String(e.message).includes('Invalid or expired') || String(e.message).includes('Bearer access')) {
        localStorage.removeItem('payguard_access_token'); localStorage.removeItem('payguard_user'); setToken(''); setUser(null);
      }
      setError(e.message);
    }
  }, [api, apiBase, token, user]);

  useEffect(() => { if (apiBase) api('/api/health').then(setHealth).catch((e) => setError(e.message)); }, [api, apiBase]);
  useEffect(() => { if (user && token) refresh(); }, [user, token, refresh]);

  const pageList = useMemo(() => user?.role === 'admin' ? [...MERCHANT_PAGES, 'Settings', 'User management'] : MERCHANT_PAGES, [user]);

  async function saveApiUrl(event) {
    event.preventDefault();
    const cleaned = apiDraft.trim().replace(/\/$/, '');
    if (!/^https?:\/\//i.test(cleaned)) { setError('Enter the full API URL, including https://'); return; }
    setBusy(true); setError('');
    try {
      const response = await fetch(`${cleaned}/api/health`, { cache: 'no-store' });
      if (!response.ok) throw new Error(`API health check failed (${response.status})`);
      setApiBase(cleaned); localStorage.setItem('payguard_api_url', cleaned); setHealth(await response.json());
    } catch (e) { setError(`Could not reach the API: ${e.message}`); }
    finally { setBusy(false); }
  }

  function acceptSession(data) {
    localStorage.setItem('payguard_access_token', data.access_token); localStorage.setItem('payguard_user', JSON.stringify(data.user));
    setToken(data.access_token); setUser(data.user); setPage('Dashboard'); setError('');
  }

  async function login(event) {
    event.preventDefault(); setBusy(true); setError('');
    try { acceptSession(await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function register(event) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      await api('/api/auth/register', { method: 'POST', body: JSON.stringify({ name: registerName, email: registerEmail, password: registerPassword }) });
      setEmail(registerEmail); setPassword(''); setAuthMode('login'); setError('Account created. Sign in with your new password.');
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function requestReset(event) {
    event.preventDefault(); setBusy(true); setError('');
    try { const result = await api('/api/auth/password-reset/request', { method: 'POST', body: JSON.stringify({ email: resetEmail }) }); setError(result.message); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function logout() {
    try { await api('/api/auth/logout', { method: 'POST' }); } catch { /* Discard the local token even if the server is offline. */ }
    localStorage.removeItem('payguard_access_token'); localStorage.removeItem('payguard_user'); setToken(''); setUser(null); setPage('Dashboard');
  }

  async function runTransactionCheck(event) {
    event.preventDefault(); setBusy(true); setError(''); setPrediction(null); setPaymentPrediction(null); setAnomalyPrediction(null);
    try {
      const [risk, status, anomaly] = await Promise.all([
        api('/api/predict-fraud', { method: 'POST', body: JSON.stringify(checkForm) }),
        api('/api/predict-payment-status', { method: 'POST', body: JSON.stringify(checkForm) }),
        api('/api/detect-anomaly', { method: 'POST', body: JSON.stringify(checkForm) }),
      ]);
      setPrediction(risk); setPaymentPrediction(status); setAnomalyPrediction(anomaly); await refresh();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function reviewAlert(alert, form) {
    setBusy(true); setError('');
    try {
      await api(`/api/alerts/${alert.alert_id}`, { method: 'PATCH', body: JSON.stringify({ alert_status: form.status, reviewed_by: user.name, review_comment: form.comment }) });
      if (alert.prediction_id) await api('/api/feedback', { method: 'POST', body: JSON.stringify({ prediction_id: alert.prediction_id, actual_result: form.actual, is_prediction_correct: form.correct, feedback_comment: form.comment }) });
      await refresh();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function downloadFile(path, filename) {
    setError('');
    try {
      const response = await api(path);
      const blob = await response.blob(); const url = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = url; link.download = filename; link.click(); URL.revokeObjectURL(url);
    } catch (e) { setError(e.message); }
  }

  async function saveThresholds(event) {
    event.preventDefault(); setBusy(true); setError('');
    try { setThresholds(await api('/api/settings/risk-thresholds', { method: 'PUT', body: JSON.stringify(thresholds) })); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function trainModel(event) {
    event.preventDefault(); setBusy(true); setError('');
    try { await api('/api/admin/models/train', { method: 'POST', body: JSON.stringify({ model_name: event.currentTarget.model.value, records: Number(event.currentTarget.records.value) }) }); await refresh(); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  const filteredTransactions = transactions.filter((tx) => {
    const matchesStatus = statusFilter === 'All' || tx.transaction_status === statusFilter;
    const matchesMethod = methodFilter === 'All' || tx.payment_method === methodFilter;
    const term = query.trim().toLowerCase();
    const matchesQuery = !term || [tx.transaction_id, tx.user_id, tx.location].some((value) => String(value || '').toLowerCase().includes(term));
    return matchesStatus && matchesMethod && matchesQuery;
  });

  if (!apiBase) return <main className="connect-screen"><div className="connect-card"><Brand/><p className="eyebrow">DEPLOYMENT CONNECTION</p><h1>Connect your API</h1><p className="muted">The Vercel frontend needs the public URL of the PayGuard FastAPI service deployed on Render.</p><form onSubmit={saveApiUrl} className="stack"><label>Render API URL<input placeholder="https://payguard-api.onrender.com" value={apiDraft} onChange={(e) => setApiDraft(e.target.value)} required/></label><button className="primary" disabled={busy}>{busy ? 'Checking…' : 'Connect and continue'}</button></form>{error && <p className="error">{error}</p>}<p className="micro">No URL is hardcoded. Your API URL is stored in this browser only.</p></div></main>;

  if (!user || !token) return <main className="auth-layout"><div className="auth-aside"><Brand/><div><p className="eyebrow">PAYMENT RISK INTELLIGENCE</p><h1>See risk earlier.<br/>Move with clarity.</h1><p>One workspace for fraud signals, payment health, and human-led review.</p></div><div className="aside-foot"><span className="pulse"/> API {health?.status === 'ok' ? 'connected' : 'checking'} · Synthetic demo environment</div></div><section className="auth-main"><div className="auth-card"><p className="eyebrow">SECURE WORKSPACE</p><h2>{authMode === 'login' ? 'Welcome back' : authMode === 'register' ? 'Create merchant account' : 'Reset your password'}</h2><p className="muted">{authMode === 'login' ? 'Choose your portal, then sign in.' : authMode === 'register' ? 'Registration creates a merchant workspace account.' : 'An administrator will verify your request and issue a temporary password.'}</p><div className="auth-tabs"><button className={authMode === 'login' ? 'selected' : ''} onClick={() => setAuthMode('login')}>Sign in</button><button className={authMode === 'register' ? 'selected' : ''} onClick={() => setAuthMode('register')}>Create account</button><button className={authMode === 'reset' ? 'selected' : ''} onClick={() => setAuthMode('reset')}>Password reset</button></div>{authMode === 'login' && <form onSubmit={login} className="stack"><label>Portal<select value={loginRole} onChange={(e) => { const role=e.target.value; setLoginRole(role); const defaults={Merchant:['merchant@demo.payguard.local','demo-merchant'],'Risk analyst':['analyst@demo.payguard.local','demo-analyst'],Administrator:['admin@demo.payguard.local','demo-admin']}[role]; setEmail(defaults[0]); setPassword(defaults[1]); }}><option>Merchant</option><option>Risk analyst</option><option>Administrator</option></select></label><label>Email<input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required/></label><label>Password<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required/></label><button className="primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button></form>}{authMode === 'register' && <form onSubmit={register} className="stack"><label>Name<input value={registerName} onChange={(e) => setRegisterName(e.target.value)} required minLength="2"/></label><label>Email<input type="email" value={registerEmail} onChange={(e) => setRegisterEmail(e.target.value)} required/></label><label>Password<input type="password" value={registerPassword} onChange={(e) => setRegisterPassword(e.target.value)} minLength="10" required/></label><button className="primary" disabled={busy}>{busy ? 'Creating…' : 'Create merchant account'}</button></form>}{authMode === 'reset' && <form onSubmit={requestReset} className="stack"><label>Account email<input type="email" value={resetEmail} onChange={(e) => setResetEmail(e.target.value)} required/></label><button className="primary" disabled={busy}>{busy ? 'Submitting…' : 'Request reset'}</button><p className="micro">This demo has no email delivery. Contact an administrator out-of-band after submitting.</p></form>}{error && <p className={error.startsWith('Account created') || error.startsWith('If this account') ? 'success' : 'error'}>{error}</p>}<div className="demo-credentials"><strong>Demo accounts</strong><span>Merchant · merchant@demo.payguard.local / demo-merchant</span><span>Risk analyst · analyst@demo.payguard.local / demo-analyst</span><span>Admin · admin@demo.payguard.local / demo-admin</span></div></div></section></main>;

  const greeting = user.name?.split(' ')[0] || 'there';
  return <div className="shell"><aside className="sidebar"><Brand/><div className="workspace-label">WORKSPACE</div><nav>{pageList.map((item) => <button key={item} className={page === item ? 'nav-item active' : 'nav-item'} onClick={() => setPage(item)}><span className="nav-dot"/>{item}</button>)}</nav><div className="sidebar-spacer"/><div className="api-health"><span className={health?.status === 'ok' ? 'health-dot live' : 'health-dot'}/><div><b>{health?.status === 'ok' ? 'API online' : 'API unavailable'}</b><small>{health?.fraud_model_loaded ? 'Trained model' : 'Rules fallback'}</small></div></div><div className="user-box"><div className="avatar">{user.name?.slice(0,1)?.toUpperCase() || 'P'}</div><div className="user-meta"><b>{user.name}</b><small>{user.role?.replace('_',' ')}</small></div><button className="icon-button" title="Sign out" onClick={logout}>↗</button></div><p className="sidebar-note">Synthetic demo data · Not affiliated with Paytm</p></aside>
    <main className="main"><header className="topbar"><div><span className="eyebrow">PAYGUARD / {page.toUpperCase()}</span><h1>{page === 'Dashboard' ? `Good day, ${greeting}.` : page}</h1></div><div className="top-actions"><span className="date-chip">{new Date().toLocaleDateString(undefined,{weekday:'short',month:'short',day:'numeric'})}</span><button className="secondary" onClick={refresh}>↻ Refresh</button></div></header>{error && <div className="notice error-notice">{error}<button onClick={() => setError('')}>×</button></div>}
      {page === 'Dashboard' && <><div className="metric-grid">{[['Total transactions',stats?.total_transactions ?? '—'],['Successful',stats?.successful_payments ?? '—'],['Failed',stats?.failed_payments ?? '—'],['Fraud count',stats?.fraud_count ?? '—'],['Success rate',stats ? `${stats.success_rate}%` : '—'],['Transaction amount',stats ? currency(stats.total_amount) : '—']].map(([label,value],i)=><article className="metric-card" key={label}><div className="metric-icon">{['↗','✓','×','!','％','₹'][i]}</div><span>{label}</span><strong>{typeof value==='number'?value.toLocaleString():value}</strong></article>)}</div><div className="inline-note">{stats?.open_alerts ?? 0} open alerts <span>·</span> Average transaction {currency(stats?.average_transaction_amount)}</div>{signals.map((signal)=><div className="notice signal" key={signal.signal}>⚠ {signal.message} Current {percent(signal.current_rate)} vs baseline {percent(signal.baseline_rate)}.</div>)}<div className="grid two"><Panel title="Daily transaction volume" subtitle="Amount settled by transaction date"><MiniChart rows={trends} field="total_amount" color="blue" formatter={currency}/></Panel><Panel title="Fraud trend" subtitle="Synthetic labeled fraud events"><MiniChart rows={trends} field="fraud_count" color="red"/></Panel></div><div className="grid two"><Panel title="Success by payment method"><SimpleBars rows={methods} label="payment_method" value="success_rate" suffix="%"/></Panel><Panel title="Top failure reasons"><SimpleBars rows={failureReasons} label="reason" value="count"/></Panel></div><Panel title="Recent transaction activity" action={<button className="text-button" onClick={()=>setPage('Fraud alerts')}>Open alerts →</button>}><TransactionTable rows={transactions.slice(0,8)}/></Panel></>}
      {page === 'Transaction checker' && <><div className="page-intro"><p>Submit a simulated payment for fraud, anomaly, and payment-outcome scoring.</p><span className="demo-pill">Human review only · Does not block transactions</span></div><div className="grid checker-grid"><form className="panel form-panel" onSubmit={runTransactionCheck}><PanelHeading title="Payment details"/><div className="form-grid"><label>Amount (INR)<input type="number" min="1" max="10000000" value={checkForm.transaction_amount} onChange={e=>setCheckForm({...checkForm,transaction_amount:Number(e.target.value)})}/></label><label>Payment method<select value={checkForm.payment_method} onChange={e=>setCheckForm({...checkForm,payment_method:e.target.value})}>{PAYMENT_METHODS.map(x=><option key={x}>{x}</option>)}</select></label><label>Device<select value={checkForm.device_type} onChange={e=>setCheckForm({...checkForm,device_type:e.target.value})}>{DEVICES.map(x=><option key={x}>{x}</option>)}</select></label><label>Location<select value={checkForm.location} onChange={e=>setCheckForm({...checkForm,location:e.target.value})}>{['Delhi','Mumbai','Bengaluru','Hyderabad','Other'].map(x=><option key={x}>{x}</option>)}</select></label><label>Previous failed payments<input type="number" min="0" value={checkForm.previous_failed_count} onChange={e=>setCheckForm({...checkForm,previous_failed_count:Number(e.target.value)})}/></label><label>Previous transactions<input type="number" min="0" value={checkForm.previous_transaction_count} onChange={e=>setCheckForm({...checkForm,previous_transaction_count:Number(e.target.value)})}/></label><label>Transaction hour<select value={checkForm.transaction_hour} onChange={e=>setCheckForm({...checkForm,transaction_hour:Number(e.target.value)})}>{Array.from({length:24},(_,i)=><option value={i} key={i}>{String(i).padStart(2,'0')}:00</option>)}</select></label><label>IP risk (0–1)<input type="number" min="0" max="1" step="0.01" value={checkForm.ip_risk_score} onChange={e=>setCheckForm({...checkForm,ip_risk_score:Number(e.target.value)})}/></label></div><div className="check-row"><label><input type="checkbox" checked={checkForm.is_new_device} onChange={e=>setCheckForm({...checkForm,is_new_device:e.target.checked})}/> New device</label><label><input type="checkbox" checked={checkForm.is_new_location} onChange={e=>setCheckForm({...checkForm,is_new_location:e.target.checked})}/> Unusual location</label><label><input type="checkbox" checked={checkForm.is_international} onChange={e=>setCheckForm({...checkForm,is_international:e.target.checked})}/> International</label></div><div className="form-grid"><label>Transactions / 10 min<input type="number" min="0" value={checkForm.transactions_in_last_10_minutes} onChange={e=>setCheckForm({...checkForm,transactions_in_last_10_minutes:Number(e.target.value)})}/></label><label>Amount vs usual ×<input type="number" min="0" step="0.5" value={checkForm.amount_deviation_ratio} onChange={e=>setCheckForm({...checkForm,amount_deviation_ratio:Number(e.target.value)})}/></label><label>Accounts per device<input type="number" min="1" value={checkForm.device_account_count} onChange={e=>setCheckForm({...checkForm,device_account_count:Number(e.target.value)})}/></label></div><button className="primary" disabled={busy}>{busy?'Scoring…':'Analyze transaction'}</button></form><div className="result-column">{prediction ? <><section className="panel score-panel"><p className="eyebrow">PREDICTION RESULT</p><div className="score-top"><div><small>Model fraud probability</small><strong>{percent(prediction.fraud_probability)}</strong></div><span className={badgeClass(prediction.risk_level)}>{prediction.risk_level} risk</span></div><div className="score-row"><span>Composite risk score</span><b>{percent(prediction.risk_score)}</b></div><div className="score-row"><span>Recommended action</span><b>{prediction.recommended_action}</b></div><div className="score-row"><span>Payment status</span><b>{paymentPrediction?.predicted_status || '—'}</b></div><div className="score-row"><span>Anomaly</span><b>{anomalyPrediction?.is_anomalous?'Flagged':'Normal'} · {anomalyPrediction?.anomaly_score?.toFixed(2)}</b></div><div className="reasons"><h3>Why this was flagged</h3>{prediction.reasons.map(x=><p key={x}>↳ {x}</p>)}</div><small className="muted">Transaction {prediction.transaction_id} · {prediction.model_version}</small></section></> : <section className="panel empty-result"><div className="empty-icon">✳</div><h2>Risk assessment</h2><p>Enter the transaction details to see model probability, risk level, explanation, and recommended action.</p><div className="risk-legend"><div><span className="low-dot"/>Low · Allow</div><div><span className="medium-dot"/>Medium · Temporarily hold</div><div><span className="high-dot"/>High · Manual review</div></div></section>}</div></div></>}
      {page === 'Fraud alerts' && <><div className="page-intro"><p>Flagged activity, sorted newest first. Analysts can record investigation outcomes.</p><select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option>All</option><option>open</option><option>reviewing</option><option>resolved</option><option>false_positive</option></select></div><Panel title={`${alerts.filter(a=>statusFilter==='All'||a.alert_status===statusFilter).length} alerts`}><AlertList rows={alerts.filter(a=>statusFilter==='All'||a.alert_status===statusFilter)} user={user} onReview={reviewAlert} busy={busy}/></Panel></>}
      {page === 'Analytics' && <><div className="page-intro"><p>Compare payment outcomes across channel, device, location, and time.</p></div><div className="grid two"><Panel title="Daily transaction volume"><MiniChart rows={trends} field="total_amount" color="blue" formatter={currency}/></Panel><Panel title="Fraud trend"><MiniChart rows={trends} field="fraud_count" color="red"/></Panel><Panel title="Success rate by payment method"><SimpleBars rows={methods} label="payment_method" value="success_rate" suffix="%"/></Panel><Panel title="Failure rate by device"><SimpleBars rows={deviceRisk} label="device_type" value="failure_rate" suffix="%"/></Panel><Panel title="Top failure reasons"><SimpleBars rows={failureReasons} label="reason" value="count"/></Panel><Panel title="Location-wise risk"><SimpleBars rows={locationRisk} label="location" value="fraud_rate" suffix="%"/></Panel></div></>}
      {page === 'Reports' && <><div className="page-intro"><p>Download synthetic transaction reports for offline analysis.</p></div><div className="grid three"><DownloadCard icon="↧" title="Transactions CSV" text={`${transactions.length} latest transaction rows`} onClick={()=>downloadFile('/api/reports/transactions.csv','payguard_transactions.csv')}/><DownloadCard icon="⚑" title="Fraud-alert CSV" text={`${alerts.length} alert records`} onClick={()=>downloadFile('/api/alerts','payguard_alerts.json')}/><DownloadCard icon="▤" title="Merchant PDF summary" text="KPIs, method performance, failure reasons" onClick={()=>downloadFile('/api/reports/summary.pdf','payguard_summary.pdf')}/></div><div className="notice info-notice">Reports contain synthetic demo records. They are not statements for real payments.</div></>}
      {page === 'Settings' && user.role === 'admin' && <><div className="page-intro"><p>Configure review thresholds and manage model artifacts.</p></div><div className="grid two"><form className="panel form-panel" onSubmit={saveThresholds}><PanelHeading title="Risk policy"/><div className="form-grid"><label>Medium threshold<input type="number" min="0" max="1" step="0.01" value={thresholds.medium_threshold} onChange={e=>setThresholds({...thresholds,medium_threshold:Number(e.target.value)})}/></label><label>High threshold<input type="number" min="0" max="1" step="0.01" value={thresholds.high_threshold} onChange={e=>setThresholds({...thresholds,high_threshold:Number(e.target.value)})}/></label></div><button className="primary">Save thresholds</button></form><Panel title="Model registry"><SimpleBars rows={models.map(m=>({...m,label:m.model_name,value:m.trained?1:0}))} label="label" value="value"/><form className="inline-form" onSubmit={trainModel}><select name="model"><option value="fraud">Fraud classifier</option><option value="success">Payment-status model</option><option value="anomaly">Anomaly model</option></select><select name="records"><option value="5000">5,000 rows</option><option value="20000">20,000 rows</option><option value="50000">50,000 rows</option></select><button className="primary" disabled={busy}>Train</button></form>{jobs.slice(0,5).map(j=><p className="micro" key={j.job_id}>{j.model_name} · {j.status} · {j.records.toLocaleString()} rows</p>)}</Panel></div></>}
      {page === 'User management' && user.role === 'admin' && <><div className="page-intro"><p>Review workspace users and password recovery requests.</p></div><div className="grid two"><Panel title="Workspace accounts">{users.map(u=><UserRow key={u.user_id} user={u} currentUser={user} api={api} onRefresh={refresh}/>)}</Panel><Panel title="Password reset requests"><ResetRequests rows={resetRequests} api={api} refresh={refresh}/></Panel></div></>}
      <footer className="footer">PayGuard AI · Synthetic educational demo · Not affiliated with Paytm</footer>
    </main></div>;
}

function Brand(){return <div className="brand"><span className="brand-mark">P</span><span>PayGuard <b>AI</b></span></div>}
function Panel({title,subtitle,action,children}){return <section className="panel"><div className="panel-head"><div><h2>{title}</h2>{subtitle&&<small>{subtitle}</small>}</div>{action}</div>{children}</section>}
function PanelHeading({title}){return <div className="panel-head"><h2>{title}</h2></div>}
function MiniChart({rows,field,color,formatter=(v)=>Number(v||0).toLocaleString()}){const data=rows.slice(-12);const max=Math.max(1,...data.map(r=>Number(r[field]||0)));return data.length?<div className="chart">{data.map((r,i)=><div className="chart-col" key={`${r.day}-${i}`} title={`${r.day}: ${formatter(r[field])}`}><div className={`chart-bar ${color}`} style={{height:`${Math.max(3,Number(r[field]||0)/max*100)}%`}}/><small>{String(r.day).slice(5)}</small></div>)}</div>:<div className="empty-chart">No trend data yet</div>}
function SimpleBars({rows,label,value,suffix=''}){if(!rows?.length)return <div className="empty-chart">No data available</div>;const max=Math.max(1,...rows.map(r=>Number(r[value]||0)));return <div className="bars">{rows.slice(0,8).map((r,i)=><div className="bar-row" key={`${r[label]}-${i}`}><span title={r[label]}>{r[label]}</span><div className="bar-track"><i style={{width:`${Math.max(2,Number(r[value]||0)/max*100)}%`}}/></div><b>{Number(r[value]||0).toFixed(suffix==='%'?1:0)}{suffix}</b></div>)}</div>}
function TransactionTable({rows}){return rows.length?<div className="table-wrap"><table><thead><tr><th>Transaction</th><th>Amount</th><th>Method</th><th>Status</th><th>Location</th><th>Time</th></tr></thead><tbody>{rows.map(tx=><tr key={tx.transaction_id}><td className="mono">{tx.transaction_id}</td><td>{currency(tx.transaction_amount)}</td><td>{tx.payment_method}</td><td><span className={badgeClass(tx.transaction_status)}>{tx.transaction_status}</span></td><td>{tx.location}</td><td>{dateTime(tx.created_at)}</td></tr>)}</tbody></table></div>:<div className="empty-chart">No transactions found</div>}
function AlertList({rows,user,onReview,busy}){const [open,setOpen]=useState(null);const [form,setForm]=useState({status:'reviewing',comment:'',actual:'fraud',correct:true});if(!rows.length)return <div className="empty-chart">No fraud alerts in this view.</div>;return <div className="table-wrap"><table><thead><tr><th>Transaction ID</th><th>User ID</th><th>Amount</th><th>Risk level</th><th>Date & time</th><th>Status</th><th/></tr></thead><tbody>{rows.map(alert=><><tr key={alert.alert_id}><td className="mono">{alert.transaction_id}</td><td>{alert.user_id||'—'}</td><td>{currency(alert.transaction_amount)}</td><td><span className={badgeClass(alert.risk_level)}>{alert.risk_level||'Unknown'}</span></td><td>{dateTime(alert.prediction_created_at||alert.created_at)}</td><td>{alert.alert_status}</td><td>{['admin','risk_analyst'].includes(user.role)&&<button className="text-button" onClick={()=>setOpen(open===alert.alert_id?null:alert.alert_id)}>{open===alert.alert_id?'Close':'Review'}</button>}</td></tr>{open===alert.alert_id&&<tr key={`${alert.alert_id}-form`}><td colSpan="7"><div className="review-box"><select value={form.status} onChange={e=>setForm({...form,status:e.target.value})}><option>reviewing</option><option>resolved</option><option value="false_positive">false_positive</option></select><input placeholder="Analyst note" value={form.comment} onChange={e=>setForm({...form,comment:e.target.value})}/><select value={form.actual} onChange={e=>setForm({...form,actual:e.target.value})}><option value="fraud">Actual: fraud</option><option value="legitimate">Actual: legitimate</option></select><label className="check-inline"><input type="checkbox" checked={form.correct} onChange={e=>setForm({...form,correct:e.target.checked})}/> Prediction correct</label><button className="primary small-button" disabled={busy} onClick={()=>onReview(alert,form)}>Save review</button></div></td></tr>}</>)}</tbody></table></div>}
function DownloadCard({icon,title,text,onClick}){return <button className="download-card" onClick={onClick}><span>{icon}</span><div><b>{title}</b><small>{text}</small></div><strong>Download →</strong></button>}
function UserRow({user,currentUser,api,onRefresh}){const [busy,setBusy]=useState(false);async function toggle(){setBusy(true);try{await api(`/api/users/${user.user_id}`,{method:'PATCH',body:JSON.stringify({is_active:!user.is_active})});await onRefresh()}finally{setBusy(false)}}return <div className="user-row"><div><b>{user.name}</b><small>{user.email} · {user.role}</small></div><span className={user.is_active?'status-active':'status-off'}>{user.is_active?'Active':'Disabled'}</span>{user.user_id!==currentUser.user_id&&<button className="text-button" disabled={busy} onClick={toggle}>{user.is_active?'Disable':'Enable'}</button>}</div>}
function ResetRequests({rows,api,refresh}){const [selected,setSelected]=useState(null);const [temporary,setTemporary]=useState('');const [busy,setBusy]=useState(false);async function resolve(){if(!selected)return;setBusy(true);try{await api(`/api/admin/password-reset-requests/${selected.reset_id}/resolve`,{method:'POST',body:JSON.stringify({temporary_password:temporary})});setTemporary('');setSelected(null);await refresh()}finally{setBusy(false)}}if(!rows.length)return <div className="empty-chart">No reset requests</div>;return <div className="reset-list">{rows.map(row=><div className="reset-row" key={row.reset_id}><div><b>{row.email}</b><small>{row.name||'Unknown account'} · {row.status} · {dateTime(row.created_at)}</small></div>{row.status==='pending'&&row.name&&<button className="text-button" onClick={()=>setSelected(row)}>Resolve</button>}</div>)}{selected&&<div className="reset-form"><label>Temporary password<input type="password" minLength="10" value={temporary} onChange={e=>setTemporary(e.target.value)}/></label><small>Verify the requester, then share this password out-of-band.</small><button className="primary" disabled={busy||temporary.length<10} onClick={resolve}>Set temporary password</button></div>}</div>}
