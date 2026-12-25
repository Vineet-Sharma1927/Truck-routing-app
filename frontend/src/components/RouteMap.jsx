import { useEffect, useRef } from 'react';
import * as maplibregl from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
maplibregl.setWorkerUrl(workerUrl);


const RISK_COLORS = {
    1: '#22c55e',
    2: '#eab308',
    3: '#f97316',
    4: '#ef4444',
    5: '#9333ea',
};

const EMPTY_FC = { type: 'FeatureCollection', features: [] };

const BASEMAP_STYLE = {
    version: 8,
    sources: {
        osm: {
            type: 'raster',
            tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
            tileSize: 256,
            attribution: '&copy; OpenStreetMap contributors',
        },
        'weather-heatmap': { type: 'geojson', data: EMPTY_FC },
        routes: { type: 'geojson', data: EMPTY_FC },
        checkpoints: { type: 'geojson', data: EMPTY_FC },
    },
    layers: [
        { id: 'osm-base', type: 'raster', source: 'osm' },
        {
            id: 'weather-heatmap-layer',
            type: 'circle',
            source: 'weather-heatmap',
            paint: {
                'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 38, 5, 65, 8, 110],
                'circle-blur': 1,
                'circle-opacity': 0.45,
                'circle-color': [
                    'match',
                    ['get', 'score'],
                    1, '#22c55e', // Low - green
                    2, '#eab308', // Moderate - yellow
                    3, '#f97316', // High - orange
                    4, '#ef4444', // Severe - red
                    5, '#9333ea', // No Travel - purple
                    '#22c55e',
                ],
            },
        },
        {
            id: 'routes-unselected',
            type: 'line',
            source: 'routes',
            filter: ['!=', ['get', 'selected'], true],
            layout: { 'line-join': 'round', 'line-cap': 'round' },
            paint: {
                'line-color': '#64748b',
                'line-width': 4,
                'line-opacity': 0.6,
                'line-dasharray': [2, 1.5],
            },
        },
        {
            id: 'routes-selected',
            type: 'line',
            source: 'routes',
            filter: ['==', ['get', 'selected'], true],
            layout: { 'line-join': 'round', 'line-cap': 'round' },
            paint: {
                'line-color': '#2563eb',
                'line-width': 6,
                'line-opacity': 0.95,
            },
        },
        {
            id: 'checkpoints-layer',
            type: 'circle',
            source: 'checkpoints',
            paint: {
                'circle-radius': ['case', ['==', ['get', 'selected'], true], 7, 4],
                'circle-color': ['get', 'color'],
                'circle-stroke-width': 2,
                'circle-stroke-color': '#ffffff',
                'circle-opacity': ['case', ['==', ['get', 'selected'], true], 1, 0.5],
            },
        },
    ],
};

const WEIGHT_BY_SCORE = { 1: 0.12, 2: 0.4, 3: 0.65, 4: 0.85, 5: 1.0 };

function buildHeatmapGeoJSON(heatmap, hourIdx) {
    if (!heatmap?.points?.length) return EMPTY_FC;
    return {
        type: 'FeatureCollection',
        features: heatmap.points.map((pt) => {
            const score = pt.scores[hourIdx] ?? 1;
            const weight = WEIGHT_BY_SCORE[score] ?? 0.12;
            return {
                type: 'Feature',
                geometry: { type: 'Point', coordinates: [pt.lon, pt.lat] },
                properties: { weight, score },
            };
        }),
    };
}

export default function RouteMap({ data, selectedRouteId, forecastHour, showHeatmap }) {
    const containerRef = useRef(null);
    const mapRef = useRef(null);
    const popupRef = useRef(null);

    // 1. Initialize map once
    useEffect(() => {
        const map = new maplibregl.Map({
            container: containerRef.current,
            style: BASEMAP_STYLE,
            center: [-95.7129, 37.0902],
            zoom: 4,
        });

        map.addControl(new maplibregl.NavigationControl(), 'top-right');
        mapRef.current = map;

        map.on('click', 'checkpoints-layer', (e) => {
            const props = e.features[0].properties;
            const coords = e.features[0].geometry.coordinates.slice();

            if (popupRef.current) popupRef.current.remove();
            popupRef.current = new maplibregl.Popup({ offset: 12 })
                .setLngLat(coords)
                .setHTML(`
          <div style="font-family: system-ui, sans-serif; font-size: 12px; line-height: 1.45; min-width: 190px; color: #0f172a;">
            <div style="font-weight: 700; margin-bottom: 4px; color: ${props.color};">
              ${props.risk_level} Risk &bull; Mile ${props.mile}
            </div>
            <div><strong>Route:</strong> ${props.route_name}</div>
            <div><strong>ETA:</strong> ${new Date(props.eta_iso).toLocaleString()}</div>
            <hr style="margin: 6px 0; border-color: #e2e8f0;" />
            <div>Wind: <strong>${props.wind_mph} mph</strong></div>
            <div>Rain: <strong>${props.rain_in_hr} in/hr</strong></div>
            <div>Snow: <strong>${props.snow_in_hr} in/hr</strong></div>
            <div style="margin-top: 4px; color: #475569; font-size: 11px;">${props.drivers}</div>
          </div>
        `)
                .addTo(map);
        });

        map.on('mouseenter', 'checkpoints-layer', () => {
            map.getCanvas().style.cursor = 'pointer';
        });
        map.on('mouseleave', 'checkpoints-layer', () => {
            map.getCanvas().style.cursor = '';
        });

        return () => {
            map.remove();
            mapRef.current = null;
        };
    }, []);

    // 2. Sync routes & checkpoints
    useEffect(() => {
        const map = mapRef.current;
        if (!map || !data) return;

        const applyRoutes = () => {
            const routeSource = map.getSource('routes');
            const cpSource = map.getSource('checkpoints');
            if (!routeSource || !cpSource) return;

            const routeFeatures = data.routes.map((r) => ({
                type: 'Feature',
                geometry: r.geometry_geojson,
                properties: {
                    id: r.id,
                    name: r.name,
                    selected: r.id === selectedRouteId,
                },
            }));

            const checkpointFeatures = data.routes.flatMap((r) =>
                r.checkpoints.map((cp) => ({
                    type: 'Feature',
                    geometry: { type: 'Point', coordinates: [cp.lon, cp.lat] },
                    properties: {
                        route_name: r.name,
                        selected: r.id === selectedRouteId,
                        mile: cp.distance_from_start_miles,
                        eta_iso: cp.eta_iso,
                        risk_level: cp.risk_level,
                        color: RISK_COLORS[cp.risk_score] || '#22c55e',
                        wind_mph: cp.weather.wind_mph,
                        rain_in_hr: cp.weather.rain_in_hr,
                        snow_in_hr: cp.weather.snow_in_hr,
                        drivers: cp.drivers.join(', '),
                    },
                }))
            );

            routeSource.setData({ type: 'FeatureCollection', features: routeFeatures });
            cpSource.setData({ type: 'FeatureCollection', features: checkpointFeatures });

            const bounds = new maplibregl.LngLatBounds();
            data.routes.forEach((r) =>
                r.geometry_geojson.coordinates.forEach((coord) => bounds.extend(coord))
            );
            if (!bounds.isEmpty()) {
                map.fitBounds(bounds, { padding: 60, duration: 600 });
            }
        };

        if (map.getSource('routes')) {
            applyRoutes();
        } else {
            map.once('styledata', applyRoutes);
        }
    }, [data, selectedRouteId]);

    // 3. Sync heatmap (60fps slider)
    useEffect(() => {
        const map = mapRef.current;
        if (!map) return;

        const applyHeatmap = () => {
            const hmSource = map.getSource('weather-heatmap');
            if (!hmSource) return;

            map.setLayoutProperty(
                'weather-heatmap-layer',
                'visibility',
                showHeatmap ? 'visible' : 'none'
            );

            if (data?.heatmap) {
                hmSource.setData(buildHeatmapGeoJSON(data.heatmap, forecastHour));
            }
        };

        if (map.getSource('weather-heatmap')) {
            applyHeatmap();
        } else {
            map.once('styledata', applyHeatmap);
        }
    }, [data, forecastHour, showHeatmap]);

    return <div ref={containerRef} className="w-full h-full" />;
}