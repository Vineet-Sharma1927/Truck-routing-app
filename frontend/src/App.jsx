import { useState, useEffect } from 'react';
import { Play, Pause, AlertTriangle, CheckCircle2, Truck, Layers } from 'lucide-react';
import RouteMap from './components/RouteMap';

const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

function formatDuration(seconds) {
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.round((seconds % 3600) / 60);
  return `${hrs}h ${mins}m`;
}

function defaultDepartureLocal() {
  const now = new Date();
  now.setMinutes(0, 0, 0);
  const offset = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 16);
}

export default function App() {
  const [origin, setOrigin] = useState('Chicago, IL');
  const [destination, setDestination] = useState('Denver, CO');
  const [departureTime, setDepartureTime] = useState(defaultDepartureLocal);
  const [loadWeight, setLoadWeight] = useState(45000);
  const [intervalMiles, setIntervalMiles] = useState(50);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [planData, setPlanData] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);

  const [forecastHour, setForecastHour] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [showHeatmap, setShowHeatmap] = useState(true);

  const maxHour = Math.max(0, (planData?.heatmap?.timestamps?.length || 49) - 1);

  useEffect(() => {
    if (!isPlaying || !planData) return;
    const timer = setInterval(() => {
      setForecastHour((prev) => (prev >= maxHour ? 0 : prev + 1));
    }, 300);
    return () => clearInterval(timer);
  }, [isPlaying, planData, maxHour]);

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError('');
    setIsPlaying(false);

    try {
      const res = await fetch(`${API_BASE}/api/plan-route/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          origin,
          destination,
          departure_time: new Date(departureTime).toISOString(),
          load_weight_lb: Number(loadWeight),
          sample_interval_miles: Number(intervalMiles),
        }),
      });

      const json = await res.json();
      if (!res.ok) {
        throw new Error(json.error || 'Failed to plan route.');
      }

      setPlanData(json);
      setSelectedRouteId(json.routes[0]?.id || null);
      setForecastHour(0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const currentTimestamp = planData?.heatmap?.timestamps?.[forecastHour];

  return (
    <div className="flex h-screen w-screen bg-stone-50 text-zinc-900 antialiased">
      {/* Left Sidebar */}
      <aside className="w-96 flex-shrink-0 bg-white border-r border-zinc-200 flex flex-col overflow-hidden shadow-sm z-10">
        <div className="px-5 py-4 border-b border-zinc-200 flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-zinc-900 text-white flex items-center justify-center">
            <Truck className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-semibold text-sm tracking-tight text-zinc-900">
              Spotter Weather Routing
            </h1>
            <p className="text-xs text-zinc-500">Load-Aware Truck Dispatch</p>
          </div>
        </div>

        {/* Input Form */}
        <form onSubmit={handleSubmit} className="p-5 space-y-3.5 border-b border-zinc-200 text-sm bg-stone-50/50">
          <div>
            <label className="block text-xs font-medium text-zinc-600 mb-1">Origin</label>
            <input
              type="text"
              required
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              className="w-full px-3 py-2 rounded-md bg-white border border-zinc-300 text-zinc-900 text-sm focus:outline-none focus:border-zinc-900 focus:ring-1 focus:ring-zinc-900 transition"
              placeholder="e.g. Chicago, IL"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-600 mb-1">Destination</label>
            <input
              type="text"
              required
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              className="w-full px-3 py-2 rounded-md bg-white border border-zinc-300 text-zinc-900 text-sm focus:outline-none focus:border-zinc-900 focus:ring-1 focus:ring-zinc-900 transition"
              placeholder="e.g. Denver, CO"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-zinc-600 mb-1">Departure Date & Time</label>
            <input
              type="datetime-local"
              required
              value={departureTime}
              onChange={(e) => setDepartureTime(e.target.value)}
              className="w-full px-3 py-2 rounded-md bg-white border border-zinc-300 text-zinc-900 text-sm focus:outline-none focus:border-zinc-900 focus:ring-1 focus:ring-zinc-900 transition"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-zinc-600 mb-1">Load Weight (lb)</label>
              <input
                type="number"
                min="0"
                max="200000"
                step="1000"
                required
                value={loadWeight}
                onChange={(e) => setLoadWeight(e.target.value)}
                className="w-full px-3 py-2 rounded-md bg-white border border-zinc-300 text-zinc-900 text-sm focus:outline-none focus:border-zinc-900 focus:ring-1 focus:ring-zinc-900 transition"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-zinc-600 mb-1">Sample Every</label>
              <select
                value={intervalMiles}
                onChange={(e) => setIntervalMiles(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-md bg-white border border-zinc-300 text-zinc-900 text-sm focus:outline-none focus:border-zinc-900 focus:ring-1 focus:ring-zinc-900 transition"
              >
                <option value={10}>10 miles</option>
                <option value={25}>25 miles</option>
                <option value={50}>50 miles</option>
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-md bg-zinc-900 hover:bg-zinc-800 disabled:opacity-50 text-white font-medium text-sm transition cursor-pointer shadow-xs"
          >
            {loading ? 'Analyzing Routes & Weather...' : 'Find Safest Route'}
          </button>

          {error && (
            <div className="p-2.5 rounded-md bg-red-50 border border-red-200 text-red-700 text-xs">
              {error}
            </div>
          )}
        </form>

        {/* Route Cards */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-white">
          {!planData && (
            <p className="text-xs text-zinc-400 text-center mt-8">
              Enter trip details to compare 3 weather-scored routes.
            </p>
          )}

          {planData?.routes.map((route) => {
            const rs = route.risk_summary;
            const isSelected = route.id === selectedRouteId;

            return (
              <div
                key={route.id}
                onClick={() => setSelectedRouteId(route.id)}
                className={`p-3.5 rounded-lg border cursor-pointer transition ${
                  isSelected
                    ? 'bg-stone-50 border-zinc-900 ring-1 ring-zinc-900 shadow-xs'
                    : 'bg-white border-zinc-200 hover:border-zinc-400'
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold text-sm text-zinc-900">
                    #{route.rank} {route.name}
                  </span>
                  {route.is_recommended && (
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                      <CheckCircle2 className="w-3 h-3" /> Recommended
                    </span>
                  )}
                </div>

                {rs.has_no_travel && (
                  <div className="flex items-center gap-1.5 text-xs text-purple-800 bg-purple-50 border border-purple-200 rounded-md px-2.5 py-1.5 mb-2.5">
                    <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
                    <span>No Travel advisory ({rs.no_travel_miles} mi)</span>
                  </div>
                )}

                <div className="grid grid-cols-3 gap-2 text-xs mb-2.5">
                  <div>
                    <div className="text-zinc-500">Distance</div>
                    <div className="font-semibold text-zinc-900">{route.distance_miles} mi</div>
                  </div>
                  <div>
                    <div className="text-zinc-500">ETA Time</div>
                    <div className="font-semibold text-zinc-900">{formatDuration(route.duration_seconds)}</div>
                  </div>
                  <div>
                    <div className="text-zinc-500">Avg Risk</div>
                    <div className="font-semibold text-zinc-900">{rs.avg_risk} / 5</div>
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5 text-[11px] font-medium">
                  <span className="px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200/70">
                    Severe: {rs.severe_miles} mi
                  </span>
                  <span className="px-2 py-0.5 rounded bg-orange-50 text-orange-700 border border-orange-200/70">
                    High: {rs.high_miles} mi
                  </span>
                  <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200/70">
                    Mod: {rs.moderate_miles} mi
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </aside>

      {/* Main Map Area */}
      <main className="flex-1 relative">
        <RouteMap
          data={planData}
          selectedRouteId={selectedRouteId}
          forecastHour={forecastHour}
          showHeatmap={showHeatmap}
        />

        {/* Risk Legend */}
        <div className="absolute top-4 left-4 bg-white/95 backdrop-blur border border-zinc-200 rounded-lg px-3.5 py-2 text-xs text-zinc-700 flex items-center gap-3 shadow-md">
          <span className="font-semibold text-zinc-900">Risk:</span>
          {[
            ['Low', 'bg-green-500'],
            ['Mod', 'bg-yellow-500'],
            ['High', 'bg-orange-500'],
            ['Severe', 'bg-red-500'],
            ['No Travel', 'bg-purple-600'],
          ].map(([label, cls]) => (
            <span key={label} className="flex items-center gap-1.5">
              <span className={`w-2.5 h-2.5 rounded-full ${cls}`} />
              {label}
            </span>
          ))}
        </div>

        {/* 0-48h Weather Heatmap Slider */}
        {planData && (
          <div className="absolute bottom-5 left-1/2 -translate-x-1/2 w-[min(640px,90%)] bg-white/95 backdrop-blur border border-zinc-200 rounded-xl p-3.5 shadow-lg">
            <div className="flex items-center justify-between mb-2 text-xs">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setIsPlaying((p) => !p)}
                  className="p-1.5 rounded-md bg-zinc-900 hover:bg-zinc-800 text-white cursor-pointer"
                  title="Play / Pause Forecast"
                >
                  {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                </button>
                <span className="font-semibold text-zinc-900">
                  Corridor Forecast: +{forecastHour}h
                </span>
                {currentTimestamp && (
                  <span className="text-zinc-500">
                    ({new Date(currentTimestamp + 'Z').toLocaleString()})
                  </span>
                )}
              </div>

              <button
                onClick={() => setShowHeatmap((s) => !s)}
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-xs font-medium cursor-pointer transition ${
                  showHeatmap
                    ? 'bg-zinc-900 border-zinc-900 text-white'
                    : 'bg-white border-zinc-300 text-zinc-600 hover:bg-zinc-50'
                }`}
              >
                <Layers className="w-3.5 h-3.5" />
                Heatmap {showHeatmap ? 'On' : 'Off'}
              </button>
            </div>

            <input
              type="range"
              min={0}
              max={maxHour}
              value={forecastHour}
              onChange={(e) => {
                setIsPlaying(false);
                setForecastHour(Number(e.target.value));
              }}
              className="w-full accent-zinc-900 cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-zinc-500 mt-1">
              <span>0h (Departure)</span>
              <span>+12h</span>
              <span>+24h</span>
              <span>+36h</span>
              <span>+{maxHour}h</span>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}