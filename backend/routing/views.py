from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .serializers import RoutePlanRequestSerializer
from .services.routing_client import geocode_place, get_three_routes
from .services.geo_utils import sample_route_checkpoints
from .services.weather_client import enrich_checkpoints_with_weather, build_corridor_heatmap
from .services.risk_engine import summarize_route_risk, rank_routes


class PlanRouteView(APIView):
    def post(self, request):
        serializer = RoutePlanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        try:
            origin = geocode_place(data["origin"])
            destination = geocode_place(data["destination"])
            routes = get_three_routes(origin, destination)

            for route in routes:
                route["checkpoints"] = sample_route_checkpoints(
                    coords=route["coords"],
                    total_distance_miles=route["distance_miles"],
                    total_duration_seconds=route["duration_seconds"],
                    departure_time=data["departure_time"],
                    interval_miles=data["sample_interval_miles"],
                )

            enrich_checkpoints_with_weather(routes, data["load_weight_lb"])

            for route in routes:
                route["risk_summary"] = summarize_route_risk(
                    route["checkpoints"], route["distance_miles"]
                )

            ranked_routes = rank_routes(routes)
            heatmap = build_corridor_heatmap(
                ranked_routes, data["departure_time"], data["load_weight_lb"]
            )

            # Convert coords to GeoJSON [lon, lat] for MapLibre GL JS
            for route in ranked_routes:
                route["geometry_geojson"] = {
                    "type": "LineString",
                    "coordinates": [[lon, lat] for lat, lon in route["coords"]],
                }
                del route["coords"]

            return Response({
                "origin": origin,
                "destination": destination,
                "routes": ranked_routes,
                "heatmap": heatmap,
            })

        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"error": f"Routing/weather service error: {str(e)}"}, status=status.HTTP_502_BAD_GATEWAY)