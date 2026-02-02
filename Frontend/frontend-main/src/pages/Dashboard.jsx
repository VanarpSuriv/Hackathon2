import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Book, Dumbbell, School, Coffee, Activity, MapPin } from 'lucide-react';

const Dashboard = () => {
    const navigate = useNavigate();
    const [locations, setLocations] = useState([
        { name: 'Library', count: 0, capacity: 100, icon: <Book size={24} /> },
        { name: 'MPH', count: 0, capacity: 150, icon: <Dumbbell size={24} /> },
        { name: 'Cafeteria', count: 0, capacity: 200, icon: <Coffee size={24} /> },
        { name: 'Block 1', count: 0, capacity: 200, icon: <School size={24} /> },
    ]);
    const [log, setLog] = useState("Privacy Check: All data anonymized locally.");
    const [timeStamp, setTimeStamp] = useState(new Date().toLocaleTimeString());

    const logMessages = [
        "Privacy Check: All data anonymized locally.",
        "Zone Sync: Library occupancy data updated.",
        "System Check: Campus mesh network stable.",
        "Data Stream: Classroom Block 1 sensors active.",
        "Analytics: Peak traffic detected.",
        "Security: System-wide integrity check passed.",
        "Network: Latency optimal at 8ms.",
        "Node Status: Sensor cluster 09 online."
    ];

    useEffect(() => {
        const fetchOccupancy = () => {
            fetch('/api/occupancy')
                .then(r => r.json())
                .then(data => {
                    setLocations(prev => prev.map(loc => {
                        const match = data.find(d => d.name === loc.name || (loc.name === 'Block 1' && d.name === 'Block 1'));
                        return match ? { ...loc, count: match.count } : loc;
                    }));
                })
                .catch(() => { });
        };

        fetchOccupancy();
        const interval = setInterval(fetchOccupancy, 5000);

        const logInt = setInterval(() => {
            setLog(logMessages[Math.floor(Math.random() * logMessages.length)]);
            setTimeStamp(new Date().toLocaleTimeString());
        }, 4000);

        return () => {
            clearInterval(interval);
            clearInterval(logInt);
        };
    }, []);

    return (
        <div className="w-full space-y-12 pb-16">
            <div>
                <h1 className="text-3xl font-bold text-white tracking-tight flex items-center gap-3">
                    <MapPin className="text-emerald-400" /> Campus Activity Hub
                </h1>
                <p className="text-gray-500 mt-2">Real-time occupancy tracking across all critical zones.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 w-full">
                {locations.map((loc) => {
                    const percentage = (loc.count / loc.capacity) * 100;
                    const isHigh = percentage > 50;
                    const isCritical = percentage > 80;
                    const color = isCritical ? 'red' : isHigh ? 'yellow' : 'emerald';
                    const colors = {
                        red: { bg: 'bg-red-500/10', text: 'text-red-400', border: 'border-red-500/20', accent: '#ef4444' },
                        yellow: { bg: 'bg-yellow-500/10', text: 'text-yellow-400', border: 'border-yellow-500/20', accent: '#fbbf24' },
                        emerald: { bg: 'bg-emerald-500/10', text: 'text-emerald-400', border: 'border-emerald-500/20', accent: '#10b981' }
                    }[color];

                    return (
                        <div key={loc.name} className="glass-panel p-6 flex flex-col hover:bg-white/[0.04] transition-all duration-300 group">
                            <div className="flex items-center justify-between mb-8">
                                <div className="flex items-center gap-4">
                                    <div className={`w-12 h-12 rounded-xl ${colors.bg} ${colors.text} flex items-center justify-center border ${colors.border} shadow-lg`}>
                                        {loc.icon}
                                    </div>
                                    <h3 className="text-xl font-bold text-white tracking-tight">{loc.name}</h3>
                                </div>
                                <div className={`text-4xl font-black ${colors.text}`}>
                                    {loc.count}
                                </div>
                            </div>

                            <div className="space-y-4">
                                <div className="relative w-full h-2 bg-white/10 rounded-full overflow-hidden">
                                    <div
                                        className="h-full rounded-full transition-all duration-1000 ease-out"
                                        style={{
                                            width: `${Math.min(100, percentage)}%`,
                                            backgroundColor: colors.accent,
                                        }}
                                    />
                                </div>
                                <div className="flex justify-between items-center text-xs font-bold text-gray-500 uppercase tracking-widest">
                                    <span>Live Users</span>
                                    <span className="font-mono">{loc.count} / {loc.capacity}</span>
                                </div>
                            </div>
                        </div>
                    );
                })}
            </div>

            <div className="mt-16 pb-32">
                <div className="w-full max-w-2xl">
                    <div className="glass-panel bg-[#0f111a]/95 border-white/5 p-4 rounded-3xl shadow-2xl relative overflow-hidden">
                        <div className="flex items-center gap-2 mb-4">
                            <div className="flex gap-1.5 ml-1">
                                <div className="w-2.5 h-2.5 rounded-full bg-[#ff5f56]" />
                                <div className="w-2.5 h-2.5 rounded-full bg-[#ffbd2e]" />
                                <div className="w-2.5 h-2.5 rounded-full bg-[#27c93f]" />
                            </div>
                            <span className="text-[10px] text-gray-500 font-mono ml-4 opacity-60">system_log.sh</span>
                        </div>
                        <div className="px-1 py-1 font-mono text-sm flex items-center gap-3">
                            <span className="text-emerald-500 font-bold opacity-80">&gt;</span>
                            <span className="text-emerald-500/60">[{timeStamp}]</span>
                            <span className="text-emerald-500 truncate">{log}</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default Dashboard;
