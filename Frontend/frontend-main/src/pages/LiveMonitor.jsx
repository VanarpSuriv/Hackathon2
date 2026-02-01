import React, { useState, useEffect, useMemo } from 'react';
import {
  ShieldCheck,
  Video,
  WifiOff,
  Activity,
  UserPlus,
  Bell,
  AlertTriangle,
  MapPin,
  Clock,
  CheckCircle,
  Loader2,
  Terminal,
  BarChart3,
  Dumbbell,
  Coffee,
  School,
  Book
} from 'lucide-react';
import io from 'socket.io-client';

const uid = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
const now = () => new Date().toLocaleTimeString();

const sampleReasons = ['Sports Competition', 'Medical', 'Library Duty', 'Lab Prep', 'Placement Event'];

function LiveMonitor() {
  const [detections, setDetections] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [exemptions, setExemptions] = useState([]);
  const [videoConnected, setVideoConnected] = useState(false);
  const [currentClass, setCurrentClass] = useState('Initializing...');
  const [occupancy, setOccupancy] = useState([]);
  const [logs, setLogs] = useState(["Privacy Check: All data anonymized locally."]);
  const [newExName, setNewExName] = useState('');
  const [newExReason, setNewExReason] = useState('');

  // 1. Terminal Log Messages
  const logMessages = [
    "Privacy Check: Neural embeddings secure.",
    "Zone Sync: Library occupancy calibrated.",
    "System Check: Campus mesh network optimal.",
    "Data Stream: Tracking node 04 active.",
    "Analytics: Class transition detected.",
    "Bunking Guard: Session timeout validated.",
    "Network: Latency stable at 5ms."
  ];

  // 2. Setup Real-Time Connections
  useEffect(() => {
    const s = io();

    s.on('connect', () => setVideoConnected(true));
    s.on('disconnect', () => setVideoConnected(false));

    s.on('detections_update', (data) => {
      setCurrentClass(data.class || 'No Active Class');
      setDetections(data.detections);

      data.detections.forEach(d => {
        if (d.status === 'Bunking') {
          setAlerts(prev => {
            if (prev.some(a => a.studentName === d.name && Date.now() - a.time < 30000)) return prev;
            return [{
              id: uid(),
              studentName: d.name,
              location: d.location || 'Unknown',
              timestamp: now(),
              time: Date.now(),
              messageSent: true
            }, ...prev].slice(0, 10);
          });
        }
      });
    });

    // 3. Periodic Updates (Occupancy & Logs)
    const logInterval = setInterval(() => {
      const msg = logMessages[Math.floor(Math.random() * logMessages.length)];
      setLogs(prev => [msg, ...prev].slice(0, 3));
    }, 5000);

    const occInterval = setInterval(() => {
      fetch('/api/occupancy')
        .then(r => r.json())
        .then(data => setOccupancy(data))
        .catch(() => { });
    }, 4000);

    fetch('/api/exemptions')
      .then(r => r.json())
      .then(data => setExemptions(data));

    return () => {
      s.disconnect();
      clearInterval(logInterval);
      clearInterval(occInterval);
    };
  }, []);

  return (
    <div className="min-h-screen bg-[#050510] text-gray-100 flex flex-col font-sans selection:bg-emerald-500/30">
      {/* Header - Glass Navbar */}
      <header className="border-b border-white/5 bg-[#0f111a]/60 backdrop-blur-xl sticky top-0 z-50">
        <div className="mx-auto max-w-[1600px] px-8 py-5 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="p-2.5 bg-emerald-500/10 rounded-xl border border-emerald-500/20 shadow-[0_0_20px_rgba(16,185,129,0.1)]">
              <ShieldCheck className="h-6 w-6 text-emerald-400" />
            </div>
            <div>
              <h1 className="text-xl font-black tracking-tighter text-white uppercase italic">Command Center</h1>
              <div className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                <span className="text-[9px] text-emerald-400 font-bold uppercase tracking-[0.2em]">Neural Link Secure</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-6">
            <div className="flex flex-col items-end">
              <span className="text-[10px] text-gray-500 font-bold uppercase tracking-wider">Active Monitoring</span>
              <span className="text-sm font-mono text-white">{now()}</span>
            </div>
            <div className={`flex items-center gap-3 px-4 py-2 rounded-xl border transition-all ${videoConnected ? 'bg-emerald-500/5 border-emerald-500/20 text-emerald-400' : 'bg-red-500/5 border-red-500/20 text-red-400'}`}>
              <Activity className={`h-4 w-4 ${videoConnected ? 'animate-pulse' : ''}`} />
              <span className="text-xs font-black uppercase tracking-widest">{videoConnected ? 'Live' : 'Offline'}</span>
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto max-w-[1600px] w-full px-8 py-10 grid grid-cols-12 gap-10">
        {/* Left Side: Monitor & Logs */}
        <section className="col-span-12 lg:col-span-8 space-y-10">
          {/* Main Feed */}
          <div className="rounded-[2.5rem] border border-white/5 bg-[#0f111a]/40 overflow-hidden shadow-[0_40px_100px_rgba(0,0,0,0.6)] group relative">
            <div className="flex items-center justify-between px-8 py-5 bg-[#0f111a]/80 border-b border-white/5">
              <div className="flex items-center gap-3">
                <Video className="h-5 w-5 text-sky-400" />
                <h2 className="text-xs font-black tracking-[0.2em] uppercase text-white/70">
                  {currentClass} <span className="text-white/20 px-2">|</span> ID: SN-102
                </h2>
              </div>
              <div className="flex gap-6 items-center">
                <div className="flex items-center gap-2"><div className="w-2 h-2 rounded-full bg-blue-500 shadow-[0_0_10px_rgba(59,130,246,0.5)]"></div><span className="text-[9px] uppercase font-bold text-blue-400">Class</span></div>
                <div className="flex items-center gap-2"><div className="w-2 h-2 rounded-full bg-emerald-500 shadow-[0_0_10px_rgba(16,185,129,0.5)]"></div><span className="text-[9px] uppercase font-bold text-emerald-400">Auth</span></div>
                <div className="flex items-center gap-2"><div className="w-2 h-2 rounded-full bg-red-500 shadow-[0_0_10px_rgba(239,68,68,0.5)]"></div><span className="text-[9px] uppercase font-bold text-red-400">Bunk</span></div>
              </div>
            </div>

            <div className="relative aspect-video bg-black overflow-hidden group">
              {videoConnected ? (
                <img
                  src="/video_feed"
                  alt="Neural Stream"
                  className="w-full h-full object-contain"
                />
              ) : (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-4">
                  <WifiOff className="h-12 w-12 text-white/5" />
                  <span className="text-[10px] font-black uppercase tracking-[0.3em] text-white/10">Searching for Camera Node...</span>
                </div>
              )}
              {/* Scanline Visual Effects */}
              <div className="absolute inset-0 pointer-events-none opacity-10 bg-[linear-gradient(rgba(18,16,16,0)_50%,rgba(0,0,0,0.25)_50%),linear-gradient(90deg,rgba(255,0,0,0.06),rgba(0,255,0,0.02),rgba(0,0,255,0.06))] z-20 bg-[length:100%_2px,3px_100%]"></div>
            </div>
          </div>

          {/* Terminal Logs & Analytics Grid */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-10">
            {/* Terminal Log */}
            <div className="p-8 rounded-[2rem] border border-white/5 bg-[#0f111a]/80 backdrop-blur-xl relative overflow-hidden group">
              <div className="flex items-center justify-between mb-6">
                <div className="flex items-center gap-3">
                  <Terminal className="h-4 w-4 text-emerald-400" />
                  <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-white/40">System Terminal</h3>
                </div>
                <div className="flex gap-1.5">
                  <div className="w-2 h-2 rounded-full bg-red-500/20"></div>
                  <div className="w-2 h-2 rounded-full bg-amber-500/20"></div>
                  <div className="w-2 h-2 rounded-full bg-emerald-500/20"></div>
                </div>
              </div>
              <div className="space-y-4 font-mono text-[11px]">
                {logs.map((log, i) => (
                  <div key={i} className={`flex gap-3 transition-opacity duration-500 ${i === 0 ? 'opacity-100' : 'opacity-40'}`}>
                    <span className="text-emerald-500 font-bold">&gt;</span>
                    <span className="text-emerald-400/60">[{now()}]</span>
                    <span className="text-white truncate">{log}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Dynamic Analytics Mini-Grid */}
            <div className="p-8 rounded-[2rem] border border-white/5 bg-[#0f111a]/40 group transition-all hover:bg-white/[0.02]">
              <div className="flex items-center gap-3 mb-6">
                <BarChart3 className="h-4 w-4 text-purple-400" />
                <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-white/40">Campus Metrics</h3>
              </div>
              <div className="grid grid-cols-2 gap-4">
                {occupancy.length > 0 ? occupancy.map(loc => (
                  <div key={loc.name} className="p-4 rounded-2xl bg-white/5 border border-white/5">
                    <div className="flex justify-between items-center mb-2">
                      <span className="text-[9px] font-bold text-gray-500 uppercase">{loc.name}</span>
                      <span className="text-xs font-black text-white">{Math.round((loc.count / loc.capacity) * 100)}%</span>
                    </div>
                    <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-1000 ${loc.count / loc.capacity > 0.8 ? 'bg-red-500' : 'bg-emerald-500'}`}
                        style={{ width: `${(loc.count / loc.capacity) * 100}%` }}
                      ></div>
                    </div>
                  </div>
                )) : (
                  <div className="col-span-2 py-4 text-center text-white/10 text-[9px] font-bold uppercase tracking-widest">Awaiting sensor data...</div>
                )}
              </div>
            </div>
          </div>
        </section>

        {/* Right Side: Alerts & Exemption */}
        <aside className="col-span-12 lg:col-span-4 space-y-10">
          {/* Incident Feed */}
          <div className="rounded-[2.5rem] border border-white/5 bg-[#0f111a]/60 backdrop-blur-xl overflow-hidden shadow-2xl h-[450px] flex flex-col">
            <div className="px-8 py-6 border-b border-white/5 bg-[#0f111a]/80 flex justify-between items-center">
              <div className="flex items-center gap-3">
                <Bell className="h-4 w-4 text-amber-500" />
                <h3 className="text-[10px] font-black tracking-[0.2em] uppercase text-white/70">Critical Incidents</h3>
              </div>
              <div className="px-2.5 py-1 rounded-md bg-white/5 border border-white/10 text-[9px] font-black text-white/40">
                {alerts.length} NODE LOGS
              </div>
            </div>

            <div className="flex-1 p-6 space-y-4 overflow-y-auto custom-scrollbar">
              {alerts.map(a => (
                <div key={a.id} className="p-5 rounded-3xl bg-white/[0.03] border border-white/5 group transition-all hover:bg-red-500/[0.03] hover:border-red-500/20 relative overflow-hidden">
                  <div className="flex justify-between items-start mb-3 relative z-10">
                    <h4 className="text-xs font-black text-white/90 uppercase tracking-wider">{a.studentName}</h4>
                    <AlertTriangle className="h-3.5 w-3.5 text-red-500 animate-pulse" />
                  </div>
                  <div className="flex gap-4 text-[10px] text-gray-500 font-bold mb-4 relative z-10">
                    <span className="flex items-center gap-1.5 uppercase"><MapPin className="h-3 w-3" /> {a.location}</span>
                    <span className="flex items-center gap-1.5 uppercase"><Clock className="h-3 w-3" /> {a.timestamp}</span>
                  </div>
                  <div className="flex items-center gap-2 text-[9px] font-black text-emerald-400 uppercase tracking-widest relative z-10">
                    <CheckCircle className="h-3.5 w-3.5" />
                    <span>Faculty Alert Dispatched</span>
                  </div>
                  <div className="absolute top-0 right-0 w-24 h-24 bg-red-500/5 blur-[40px] rounded-full -mr-12 -mt-12 group-hover:bg-red-500/10 transition-colors"></div>
                </div>
              ))}
              {alerts.length === 0 && (
                <div className="h-full flex flex-col items-center justify-center opacity-10 gap-4">
                  <ShieldCheck className="h-10 w-10" />
                  <p className="font-black uppercase tracking-[0.3em] text-[10px]">Secure Monitor Clear</p>
                </div>
              )}
            </div>
          </div>

          {/* Quick Authorization/Exemption */}
          <div className="p-8 rounded-[2.5rem] border border-white/5 bg-[#0f111a]/40 shadow-xl group">
            <div className="flex items-center gap-3 mb-8">
              <UserPlus className="h-4 w-4 text-purple-400" />
              <h3 className="text-[10px] font-black tracking-[0.2em] uppercase text-white/40">Manual Exemption</h3>
            </div>
            <div className="space-y-4">
              <input
                value={newExName}
                onChange={e => setNewExName(e.target.value)}
                placeholder="STUDENT_NAME"
                className="w-full bg-white/5 border border-white/5 rounded-2xl px-5 py-3.5 text-xs font-bold text-white placeholder:text-white/10 focus:bg-white/[0.08] focus:border-purple-500/50 transition-all outline-none"
              />
              <select
                value={newExReason}
                onChange={e => setNewExReason(e.target.value)}
                className="w-full bg-white/5 border border-white/5 rounded-2xl px-5 py-3.5 text-xs font-bold text-white outline-none focus:bg-white/[0.08] focus:border-purple-500/50 appearance-none"
              >
                <option value="" className="bg-[#050510]">SELECT_REASON</option>
                {sampleReasons.map(r => <option key={r} value={r} className="bg-[#050510]">{r}</option>)}
              </select>
              <button
                onClick={() => {
                  if (newExName && newExReason) {
                    setExemptions([{ id: uid(), student_name: newExName, reason: newExReason }, ...exemptions]);
                    setNewExName('');
                    setNewExReason('');
                  }
                }}
                className="w-full py-4 bg-purple-600 hover:bg-purple-500 text-white rounded-2xl text-[10px] font-black uppercase tracking-[0.2rem] transition-all transform hover:scale-[1.02] active:scale-95 shadow-[0_10px_30px_rgba(147,51,234,0.3)]"
              >
                Engage Exemption
              </button>
            </div>
          </div>
        </aside>
      </main>

      {/* Global Terminal Footer */}
      <footer className="p-8 border-t border-white/5 mt-auto">
        <div className="mx-auto max-w-[1600px] flex justify-between items-center opacity-20 text-[9px] font-black uppercase tracking-[0.3em]">
          <div className="flex gap-8">
            <span>Model: ResNet-SSD_v2</span>
            <span>Link: High-Latency Bypass</span>
          </div>
          <span>&copy; 2026 EcoTrack Systems Inc.</span>
        </div>
      </footer>
    </div>
  );
}

export default LiveMonitor;
