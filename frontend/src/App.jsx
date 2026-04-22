import { useState, useEffect, useRef } from "react";
import axios from "axios";

const API = "http://localhost:8000";
const WS_URL = "ws://localhost:8000/ws";

const SEGMENT_COLORS = {
  1: { bg: "#e8f4fd", border: "#3b82f6", badge: "#3b82f6", label: "დინამიური" },
  2: { bg: "#fef9e7", border: "#f59e0b", badge: "#f59e0b", label: "დინამიური" },
  3: { bg: "#fdf2f8", border: "#a855f7", badge: "#a855f7", label: "დინამიური" },
  4: { bg: "#f0fdf4", border: "#22c55e", badge: "#22c55e", label: "სტატიკური" },
};

export default function App() {
  const [segments, setSegments] = useState([]);
  const [selectedSegment, setSelectedSegment] = useState(null);
  const [members, setMembers] = useState([]);
  const [deltaLog, setDeltaLog] = useState([]);
  const [campaignLog, setCampaignLog] = useState([]);
  const [clients, setClients] = useState([]);
  const [wsEvents, setWsEvents] = useState([]);
  const [connected, setConnected] = useState(false);
  const [simResult, setSimResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("segments");

  // Simulation form state
  const [txClientId, setTxClientId] = useState("1");
  const [txAmount, setTxAmount] = useState("500");
  const [timeDays, setTimeDays] = useState("10");
  const [fieldClientId, setFieldClientId] = useState("1");
  const [fieldValue, setFieldValue] = useState("false");

  const wsRef = useRef(null);

  // WebSocket connection
  useEffect(() => {
    const connect = () => {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        setTimeout(connect, 3000);
      };
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        if (msg.type === "initial_state") {
          setSegments(msg.segments);
        } else if (msg.type === "segment_delta") {
          setWsEvents(prev => [{
            ...msg,
            ts: new Date().toLocaleTimeString()
          }, ...prev].slice(0, 30));
          // Refresh segments list
          fetchSegments();
        }
      };
    };
    connect();
    return () => wsRef.current?.close();
  }, []);

  const fetchSegments = async () => {
    const res = await axios.get(`${API}/segments`);
    setSegments(res.data);
  };

  const fetchClients = async () => {
    const res = await axios.get(`${API}/clients`);
    setClients(res.data);
  };

  useEffect(() => {
    fetchSegments();
    fetchClients();
    fetchCampaignLog();
  }, []);

  const selectSegment = async (seg) => {
    setSelectedSegment(seg);
    const [mem, delta] = await Promise.all([
      axios.get(`${API}/segments/${seg.id}/members`),
      axios.get(`${API}/segments/${seg.id}/delta`)
    ]);
    setMembers(mem.data);
    setDeltaLog(delta.data);
  };

  const fetchCampaignLog = async () => {
    const res = await axios.get(`${API}/campaign/log`);
    setCampaignLog(res.data.actions.reverse());
  };

  const simulate = async (endpoint, body) => {
    setLoading(true);
    setSimResult(null);
    try {
      const res = await axios.post(`${API}/${endpoint}`, body);
      setSimResult(res.data);
      await fetchCampaignLog();
      if (selectedSegment) await selectSegment(selectedSegment);
    } catch (e) {
      setSimResult({ error: e.response?.data?.detail || e.message });
    }
    setLoading(false);
  };

  const refreshStatic = async (segId) => {
    setLoading(true);
    await axios.post(`${API}/segments/${segId}/refresh`);
    await fetchSegments();
    if (selectedSegment?.id === segId) await selectSegment(selectedSegment);
    setLoading(false);
  };

  const card = (children, style = {}) => (
    <div style={{
      background: "#fff", borderRadius: 12, border: "1px solid #e5e7eb",
      padding: 16, ...style
    }}>{children}</div>
  );

  const badge = (text, color) => (
    <span style={{
      background: color + "22", color, border: `1px solid ${color}44`,
      borderRadius: 6, padding: "2px 8px", fontSize: 11, fontWeight: 600
    }}>{text}</span>
  );

  return (
    <div style={{ minHeight: "100vh", background: "#f8fafc", fontFamily: "system-ui, sans-serif" }}>

      {/* Header */}
      <div style={{ background: "#1e293b", color: "#fff", padding: "12px 24px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontSize: 20, fontWeight: 700 }}>Optio Segments</span>
          <span style={{ fontSize: 12, background: "#334155", padding: "2px 8px", borderRadius: 6 }}>SFE Challenge</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
          <div style={{ width: 8, height: 8, borderRadius: "50%", background: connected ? "#22c55e" : "#ef4444" }} />
          {connected ? "WebSocket დაკავშირებულია" : "კავშირი გაწყვეტილია..."}
        </div>
      </div>

      {/* Tabs */}
      <div style={{ background: "#fff", borderBottom: "1px solid #e5e7eb", padding: "0 24px", display: "flex", gap: 4 }}>
        {[
          { key: "segments", label: "სეგმენტები" },
          { key: "simulate", label: "სიმულაცია" },
          { key: "campaign", label: "კამპანიის ლოგი" },
          { key: "realtime", label: "რეალ-დრო მოვლენები" },
        ].map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)} style={{
            padding: "12px 16px", border: "none", background: "none", cursor: "pointer",
            borderBottom: activeTab === t.key ? "2px solid #3b82f6" : "2px solid transparent",
            color: activeTab === t.key ? "#3b82f6" : "#64748b",
            fontWeight: activeTab === t.key ? 600 : 400, fontSize: 14
          }}>{t.label}</button>
        ))}
      </div>

      <div style={{ padding: 24, maxWidth: 1200, margin: "0 auto" }}>

        {/* SEGMENTS TAB */}
        {activeTab === "segments" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>

            {/* Segment list */}
            <div>
              <h2 style={{ margin: "0 0 12px", fontSize: 16, fontWeight: 600 }}>სეგმენტები</h2>
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {segments.map(seg => {
                  const c = SEGMENT_COLORS[seg.id] || SEGMENT_COLORS[1];
                  return (
                    <div key={seg.id}
                      onClick={() => selectSegment(seg)}
                      style={{
                        background: c.bg, border: `1.5px solid ${selectedSegment?.id === seg.id ? c.border : c.border + "66"}`,
                        borderRadius: 10, padding: 14, cursor: "pointer",
                        boxShadow: selectedSegment?.id === seg.id ? `0 0 0 2px ${c.border}44` : "none"
                      }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span style={{ fontWeight: 600, fontSize: 14 }}>{seg.name}</span>
                        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                          {badge(c.label, c.badge)}
                          <span style={{ fontSize: 20, fontWeight: 700, color: c.border }}>{seg.member_count ?? 0}</span>
                        </div>
                      </div>
                      {seg.type === "static" && (
                        <button onClick={(e) => { e.stopPropagation(); refreshStatic(seg.id); }}
                          style={{ marginTop: 8, padding: "4px 10px", background: "#22c55e", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: 12 }}>
                          ხელით განახლება
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Segment detail */}
            <div>
              {selectedSegment ? (
                <>
                  <h2 style={{ margin: "0 0 12px", fontSize: 16, fontWeight: 600 }}>{selectedSegment.name} — წევრები ({members.length})</h2>
                  {card(
                    <div style={{ maxHeight: 200, overflowY: "auto" }}>
                      {members.length === 0
                        ? <p style={{ color: "#94a3b8", margin: 0 }}>წევრები არ არის</p>
                        : members.map(m => (
                          <div key={m.id} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", borderBottom: "1px solid #f1f5f9", fontSize: 13 }}>
                            <span>{m.name}</span>
                            <span style={{ color: "#64748b" }}>{m.total_spent.toLocaleString()}₾</span>
                          </div>
                        ))}
                    </div>
                  )}

                  <h3 style={{ margin: "16px 0 8px", fontSize: 14, fontWeight: 600 }}>Delta ისტორია</h3>
                  {card(
                    <div style={{ maxHeight: 240, overflowY: "auto" }}>
                      {deltaLog.length === 0
                        ? <p style={{ color: "#94a3b8", margin: 0 }}>ცვლილებები არ არის</p>
                        : deltaLog.map(d => (
                          <div key={d.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "5px 0", borderBottom: "1px solid #f1f5f9", fontSize: 12 }}>
                            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                              <span style={{ fontSize: 16 }}>{d.change_type === "added" ? "✅" : "❌"}</span>
                              <span>{d.name}</span>
                            </div>
                            <span style={{ color: "#94a3b8" }}>{new Date(d.changed_at).toLocaleString()}</span>
                          </div>
                        ))}
                    </div>
                  )}
                </>
              ) : (
                card(<p style={{ color: "#94a3b8", margin: 0 }}>← სეგმენტი აირჩიეთ დეტალების სანახავად</p>)
              )}
            </div>
          </div>
        )}

        {/* SIMULATE TAB */}
        {activeTab === "simulate" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>

              {card(<>
                <h3 style={{ margin: "0 0 12px", fontSize: 14, fontWeight: 600 }}>💳 ახალი ტრანზაქცია</h3>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <select value={txClientId} onChange={e => setTxClientId(e.target.value)}
                    style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 13 }}>
                    {clients.map(c => <option key={c.id} value={c.id}>{c.id}. {c.name}</option>)}
                  </select>
                  <input type="number" value={txAmount} onChange={e => setTxAmount(e.target.value)}
                    placeholder="თანხა (₾)"
                    style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 13 }} />
                  <button onClick={() => simulate("simulate/transaction", { client_id: parseInt(txClientId), amount: parseFloat(txAmount) })}
                    disabled={loading}
                    style={{ padding: "8px", background: "#3b82f6", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600 }}>
                    {loading ? "..." : "გაშვება"}
                  </button>
                </div>
              </>)}

              {card(<>
                <h3 style={{ margin: "0 0 12px", fontSize: 14, fontWeight: 600 }}>⏩ დროის გადაწევა</h3>
                <div style={{ display: "flex", gap: 8 }}>
                  <input type="number" value={timeDays} onChange={e => setTimeDays(e.target.value)}
                    placeholder="დღეების რაოდენობა"
                    style={{ flex: 1, padding: "6px 10px", borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 13 }} />
                  <button onClick={() => simulate("simulate/time", { days: parseInt(timeDays) })}
                    disabled={loading}
                    style={{ padding: "8px 16px", background: "#f59e0b", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600 }}>
                    {loading ? "..." : "გაშვება"}
                  </button>
                </div>
              </>)}

              {card(<>
                <h3 style={{ margin: "0 0 12px", fontSize: 14, fontWeight: 600 }}>✏️ ველის განახლება</h3>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <select value={fieldClientId} onChange={e => setFieldClientId(e.target.value)}
                    style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 13 }}>
                    {clients.map(c => <option key={c.id} value={c.id}>{c.id}. {c.name}</option>)}
                  </select>
                  <select value={fieldValue} onChange={e => setFieldValue(e.target.value)}
                    style={{ padding: "6px 10px", borderRadius: 6, border: "1px solid #e2e8f0", fontSize: 13 }}>
                    <option value="false">is_active → false (გამორთვა)</option>
                    <option value="true">is_active → true (ჩართვა)</option>
                  </select>
                  <button onClick={() => simulate("simulate/field-update", { client_id: parseInt(fieldClientId), field: "is_active", value: fieldValue === "true" })}
                    disabled={loading}
                    style={{ padding: "8px", background: "#a855f7", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600 }}>
                    {loading ? "..." : "გაშვება"}
                  </button>
                </div>
              </>)}

              {card(<>
                <h3 style={{ margin: "0 0 12px", fontSize: 14, fontWeight: 600 }}>📦 Bulk იმპორტი (20 კლიენტი, 4 chunk)</h3>
                <button onClick={() => simulate("simulate/bulk", {})}
                  disabled={loading}
                  style={{ padding: "8px 16px", background: "#64748b", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600, width: "100%" }}>
                  {loading ? "მუშავდება..." : "გაშვება"}
                </button>
              </>)}
            </div>

            {/* Simulation result */}
            <div>
              <h2 style={{ margin: "0 0 12px", fontSize: 16, fontWeight: 600 }}>შედეგი</h2>
              {simResult
                ? card(
                  <pre style={{ margin: 0, fontSize: 12, overflowX: "auto", whiteSpace: "pre-wrap", color: simResult.error ? "#ef4444" : "#1e293b" }}>
                    {JSON.stringify(simResult, null, 2)}
                  </pre>
                )
                : card(<p style={{ color: "#94a3b8", margin: 0 }}>სიმულაცია ჯერ არ გაშვებულა</p>)
              }
            </div>
          </div>
        )}

        {/* CAMPAIGN LOG TAB */}
        {activeTab === "campaign" && (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16, fontWeight: 600 }}>კამპანიის კონსუმერის ლოგი</h2>
              <button onClick={fetchCampaignLog}
                style={{ padding: "6px 14px", background: "#3b82f6", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: 13 }}>
                განახლება
              </button>
            </div>
            {campaignLog.length === 0
              ? card(<p style={{ color: "#94a3b8", margin: 0 }}>ლოგი ცარიელია — სიმულაციის ჩანართიდან გაუშვი მოვლენა</p>)
              : campaignLog.map((a, i) => (
                <div key={i} style={{
                  background: a.type === "send_welcome" ? "#f0fdf4" : "#fef2f2",
                  border: `1px solid ${a.type === "send_welcome" ? "#86efac" : "#fca5a5"}`,
                  borderRadius: 8, padding: "10px 14px", marginBottom: 8,
                  display: "flex", justifyContent: "space-between", alignItems: "center"
                }}>
                  <div>
                    <span style={{ fontSize: 16, marginRight: 8 }}>{a.type === "send_welcome" ? "📨" : "🔕"}</span>
                    <span style={{ fontSize: 13 }}>{a.message}</span>
                  </div>
                  <span style={{ fontSize: 11, color: "#94a3b8", whiteSpace: "nowrap", marginLeft: 12 }}>{a.segment}</span>
                </div>
              ))}
          </div>
        )}

        {/* REALTIME TAB */}
        {activeTab === "realtime" && (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16, fontWeight: 600 }}>WebSocket მოვლენები (რეალ-დრო)</h2>
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
                <div style={{ width: 8, height: 8, borderRadius: "50%", background: connected ? "#22c55e" : "#ef4444" }} />
                {connected ? "დაკავშირებულია" : "გათიშულია"}
              </div>
            </div>
            {wsEvents.length === 0
              ? card(<p style={{ color: "#94a3b8", margin: 0 }}>მოვლენები ჯერ არ არის — სიმულაცია ჩანართიდან გაუშვი რამე</p>)
              : wsEvents.map((e, i) => (
                <div key={i} style={{
                  background: "#fff", border: "1px solid #e2e8f0",
                  borderLeft: "4px solid #3b82f6",
                  borderRadius: 8, padding: "10px 14px", marginBottom: 8,
                  display: "flex", justifyContent: "space-between", alignItems: "flex-start"
                }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 4 }}>
                      სეგმენტი #{e.segment_id} განახლდა
                    </div>
                    <div style={{ fontSize: 12, color: "#64748b" }}>
                      {e.delta.added.length > 0 && <span style={{ color: "#22c55e", marginRight: 12 }}>+{e.delta.added.length} დაემატა</span>}
                      {e.delta.removed.length > 0 && <span style={{ color: "#ef4444" }}>−{e.delta.removed.length} გამოაკლდა</span>}
                    </div>
                  </div>
                  <span style={{ fontSize: 11, color: "#94a3b8" }}>{e.ts}</span>
                </div>
              ))}
          </div>
        )}
      </div>
    </div>
  );
}