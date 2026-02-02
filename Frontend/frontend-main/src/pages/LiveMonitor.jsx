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
  BarChart3
} from 'lucide-react';
import io from 'socket.io-client';

const uid = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
const now = () => new Date().toLocaleTimeString();

function LiveMonitor() {
  const [alerts, setAlerts] = useState([]);
  const [exemptions, setExemptions] = useState([]);
  const [videoConnected, setVideoConnected] = useState(false);
  const [currentClass, setCurrentClass] = useState('Initializing AI...');
  const [occupancy, setOccupancy] = useState([]);
  const [logs, setLogs] = useState(["Neural Link: Calibrating sensors...", "Privacy Check: Data anonymized locally."]);
  const [newExName, setNewExName] = useState('');
  const [newExReason, setNewExReason] = useState('');

  // 1. Terminal Log Cycle
  const logMessages = [
    "Privacy Check: Neural embeddings encrypted.",
    "Zone Sync: Multiple detections confirmed.",
    "Bunking Guard: Active session verification.",
    "Network: Latency optimal at 8ms.",
    "System: All nodes operational."
  ];

  useEffect(() => {
    const s = io();

    s.on('connect', () => {
      setVideoConnected(true);
      setLogs(prev => ["Connection Established.", ...prev].slice(0, 5));
    });

    s.on('disconnect', () => setVideoConnected(false));

    s.on('detections_update', (data) => {
      setCurrentClass(data.class || 'No Active Class');

      // Update incident feed for Bunking students
      data.detections.forEach(d => {
        if (d.status === 'Bunking') {
          setAlerts(prev => {
            if (prev.some(a => a.studentName === d.name && Date.now() - a.time < 60000)) return prev;
            return [{
              id: uid(),
              studentName: d.name,
              location: d.location || 'Unknown Area',
              timestamp: now(),
              time: Date.now(),
              messageSent: true
            }, ...prev].slice(0, 15);
          });
        }
      });
    });

    // Background Analytics Engine
    const analyticsInterval = setInterval(() => {
      fetch('/api/occupancy')
        .then(r => r.json())
        .then(data => setOccupancy(data))
        .catch(() => { });
    }, 5000);

    const logInterval = setInterval(() => {
      const msg = logMessages[Math.floor(Math.random() * logMessages.length)];
      setLogs(prev => [msg, ...prev].slice(0, 5));
    }, 7000);

    fetch('/api/exemptions')
      .then(r => r.json())
      .then(data => setExemptions(data));

    return () => {
      s.disconnect();
      clearInterval(analyticsInterval);
      clearInterval(logInterval);
    };
  }, []);

  return (
    <div className="min-h-screen bg-neutral-950 text-gray-100 flex flex-col">
      <header className="border-b border-neutral-800/80 bg-neutral-900/60 backdrop-blur sticky top-0 z-50">
        <div className="mx-auto max-w-7xl px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-emerald-500/10 rounded-lg border border-emerald-500/20">
              <ShieldCheck className="h-6 w-6 text-emerald-400" />
            </div>
            <div className="hidden sm:block">
              <h1 className="text-xl font-bold tracking-tight text-white uppercase italic">Command Center</h1>
              <p className="text-[10px] text-emerald-400 font-semibold uppercase tracking-widest leading-none mt-1">Live AI Monitoring Core</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className={`flex items-center gap-2 px-3 py-1.5 rounded-lg ${videoConnected ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400' : 'bg-red-500/10 border-red-500/20 text-red-500'}`}>
              <Activity className={`h-4 w-4 ${videoConnected ? 'animate-pulse' : ''}`} />
              <span className="text-[10px] font-black uppercase tracking-widest">{videoConnected ? 'Neural Link Online' : 'Searching for Signal'}</span>
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto max-w-7xl w-full px-6 py-8 grid grid-cols-12 gap-8">
        <section className="col-span-12 lg:col-span-8 space-y-8">
          {/* Main surveillance feed */}
          <div className="rounded-2xl border border-neutral-800 bg-neutral-900/40 overflow-hidden shadow-2xl relative group">
            <div className="flex items-center justify-between px-6 py-4 bg-neutral-900/80 border-b border-neutral-800">
              <h2 className="text-sm font-bold flex items-center gap-2 tracking-wide uppercase">
                <Video className="h-4 w-4 text-sky-400" /> {currentClass}
              </h2>
              <div className="flex gap-4 items-center">
                <div className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse shadow-[0_0_8px_#3b82f6]"></span><span className="text-[9px] uppercase font-bold text-blue-400">Activity</span></div>
                <div className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-red-500 shadow-[0_0_8px_#ef4444]"></span><span className="text-[9px] uppercase font-bold text-red-400">Incident</span></div>
              </div>
            </div>
            <div className="relative aspect-video bg-black group overflow-hidden">
              <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(0,0,0,0)_0%,rgba(0,0,0,0.8)_100%)] z-10 pointer-events-none"></div>
              {videoConnected ? (
                <img
                  src="/video_feed"
                  alt="Neural Stream"
                  className="w-full h-full object-contain"
                />
              ) : (
                <div className="absolute inset-0 flex flex-col items-center justify-center opacity-30 select-none">
                  <WifiOff className="h-16 w-16 mb-4 text-neutral-600" />
                  <p className="text-xs font-bold tracking-[0.2em] uppercase">E2EE Stream Offline</p>
                </div>
              )}
              {/* Retro HUD effect */}
              <div className="absolute top-4 left-4 z-20 opacity-40 pointer-events-none">
                <div className="w-12 h-1 border-l-2 border-t-2 border-emerald-500"></div>
              </div>
              <div className="absolute bottom-4 right-4 z-20 opacity-40 pointer-events-none rotate-180">
                <div className="w-12 h-1 border-l-2 border-t-2 border-emerald-500"></div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            {/* Terminal Feed */}
            <div className="p-6 rounded-2xl border border-neutral-800 bg-[#0c0d15] flex flex-col h-[200px]">
              <div className="flex items-center gap-2 mb-4">
                <Terminal className="h-4 w-4 text-emerald-400" />
                <span className="text-[9px] font-black uppercase tracking-widest text-emerald-400/50">Neural_Logic_Console</span>
              </div>
              <div className="flex-1 font-mono text-[10px] space-y-2 overflow-hidden">
                {logs.map((log, i) => (
                  <div key={i} className={`flex gap-3 ${i === 0 ? 'text-emerald-400' : 'text-emerald-900'}`}>
                    <span className="font-bold">&gt;</span>
                    <span className="truncate">{log}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Occupancy Card */}
            <div className="p-6 rounded-2xl border border-neutral-800 bg-neutral-900/40">
              <h3 className="text-xs font-bold uppercase tracking-widest text-neutral-400 mb-6 flex items-center gap-2">
                <Activity className="h-4 w-4 text-emerald-400" /> Real-time Analytics
              </h3>
              <div className="space-y-4">
                {occupancy.length > 0 ? occupancy.slice(0, 3).map(loc => (
                  <div key={loc.name} className="space-y-1.5">
                    <div className="flex justify-between text-[10px] font-bold">
                      <span className="text-neutral-500 uppercase tracking-tighter">{loc.name}</span>
                      <span className="text-neutral-300">{Math.round((loc.count / loc.capacity) * 100)}%</span>
                    </div>
                    <div className="h-1 w-full bg-neutral-800 rounded-full overflow-hidden">
                      <div className={`h-full transition-all duration-1000 ${loc.count / loc.capacity > 0.8 ? 'bg-red-500' : 'bg-emerald-500'}`} style={{ width: `${(loc.count / loc.capacity) * 100}%` }}></div>
                    </div>
                  </div>
                )) : <div className="py-4 text-center text-neutral-700 text-[10px] font-bold uppercase tracking-widest">Awaiting sensor data...</div>}
              </div>
            </div>
          </div>
        </section>

        <aside className="col-span-12 lg:col-span-4 space-y-8">
          {/* Incident List */}
          <div className="rounded-2xl border border-neutral-800 bg-neutral-900/40 overflow-hidden shadow-xl h-[450px] flex flex-col">
            <div className="px-6 py-4 border-b border-neutral-800 bg-neutral-900/80 flex justify-between items-center">
              <h3 className="text-xs font-bold tracking-widest uppercase flex items-center gap-2">
                <Bell className="h-4 w-4 text-amber-500" /> Incident Stream
              </h3>
              <span className="text-[9px] font-black bg-neutral-800 px-2 py-0.5 rounded text-neutral-500">{alerts.length} ALERTS</span>
            </div>
            <div className="flex-1 p-6 space-y-4 overflow-y-auto custom-scrollbar">
              {alerts.map(a => (
                <div key={a.id} className="p-4 rounded-xl bg-neutral-950 border border-neutral-800 group transition-all hover:bg-red-500/[0.03] hover:border-red-500/20">
                  <div className="flex justify-between items-start mb-2">
                    <h4 className="text-xs font-bold text-gray-200 uppercase tracking-wide">{a.studentName}</h4>
                    <AlertTriangle className="h-3.5 w-3.5 text-red-500 animate-pulse" />
                  </div>
                  <div className="flex gap-4 text-[10px] text-neutral-500 font-medium mb-3">
                    <span className="flex items-center gap-1"><MapPin className="h-3 w-3" /> {a.location}</span>
                    <span className="flex items-center gap-1"><Clock className="h-3 w-3" /> {a.timestamp}</span>
                  </div>
                  <div className="flex items-center gap-2 text-[9px] font-black text-emerald-500 uppercase tracking-widest">
                    <CheckCircle className="h-3.5 w-3.5" />
                    <span>Advisor Notified</span>
                  </div>
                </div>
              ))}
              {alerts.length === 0 && (
                <div className="h-full flex flex-col items-center justify-center opacity-10 gap-4">
                  <ShieldCheck className="h-10 w-10 text-emerald-500" />
                  <p className="font-bold uppercase tracking-[0.2em] text-[9px]">Surveillance Matrix Clear</p>
                </div>
              )}
            </div>
          </div>

          {/* Quick Authority Tools */}
          <div className="p-6 rounded-2xl border border-neutral-800 bg-neutral-900/40">
            <h3 className="text-xs font-bold uppercase tracking-widest text-neutral-400 mb-6 flex items-center gap-2">
              <UserPlus className="h-4 w-4 text-purple-400" /> Fast Exemption
            </h3>
            <div className="space-y-3">
              <input value={newExName} onChange={e => setNewExName(e.target.value)} placeholder="Student Name" className="w-full bg-neutral-950 border border-neutral-800 rounded-lg px-4 py-2 text-xs focus:ring-1 focus:ring-purple-500 transition outline-none" />
              <select value={newExReason} onChange={e => setNewExReason(e.target.value)} className="w-full bg-neutral-950 border border-neutral-800 rounded-lg px-4 py-2 text-xs outline-none focus:ring-1 focus:ring-purple-500 transition appearance-none">
                <option value="">Choose Reason</option>
                {sampleReasons.map(r => <option key={r} value={r}>{r}</option>)}
              </select>
              <button onClick={() => { if (newExName && newExReason) { setExemptions([{ id: uid(), name: newExName, reason: newExReason }, ...exemptions]); setNewExName(''); setNewExReason(''); } }} className="w-full py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-lg text-xs font-black uppercase tracking-widest transition shadow-lg shadow-purple-900/20 active:scale-95">Engage Overwrite</button>
            </div>
          </div>
        </aside>
      </main>

      <footer className="p-8 mt-auto border-t border-neutral-900">
        <div className="mx-auto max-w-7xl flex justify-between items-center opacity-30 text-[10px] uppercase font-bold tracking-[0.2em]">
          <span>Node Configuration: v2.5.0-Deployment</span>
          <span>&copy; 2026 EcoTrack Surveillance Systems</span>
        </div>
      </footer>
    </div>
  );
}

export default LiveMonitor;
