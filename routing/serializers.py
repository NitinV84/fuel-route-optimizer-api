from rest_framework import serializers

from routing.validators import validate_usa_coordinates


class CoordinateSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class RouteRequestSerializer(serializers.Serializer):
    """
    Accept either:
      - start/finish as strings ("Chicago, IL")
      - start/finish as objects {"lat": ..., "lng": ...}

    Prefer lat/lng in Postman to keep external calls to a single OSRM request.
    """

    start = serializers.JSONField()
    finish = serializers.JSONField()

    def _parse_point(self, value, field_name: str):
        if isinstance(value, str):
            text = value.strip()
            if not text:
                raise serializers.ValidationError({field_name: "Location cannot be empty."})
            return {"type": "address", "query": text}

        if isinstance(value, dict) and "lat" in value and "lng" in value:
            nested = CoordinateSerializer(data=value)
            nested.is_valid(raise_exception=True)
            lat = nested.validated_data["lat"]
            lng = nested.validated_data["lng"]
            usa_error = validate_usa_coordinates(lat, lng, field_name)
            if usa_error:
                raise serializers.ValidationError({field_name: usa_error})
            return {
                "type": "coords",
                "lat": lat,
                "lng": lng,
            }

        raise serializers.ValidationError(
            {
                field_name: (
                    'Use a string address or {"lat": <float>, "lng": <float>}.'
                )
            }
        )

    def validate(self, attrs):
        attrs["start"] = self._parse_point(attrs["start"], "start")
        attrs["finish"] = self._parse_point(attrs["finish"], "finish")

        start = attrs["start"]
        finish = attrs["finish"]
        if (
            start["type"] == "coords"
            and finish["type"] == "coords"
            and start["lat"] == finish["lat"]
            and start["lng"] == finish["lng"]
        ):
            raise serializers.ValidationError(
                {"finish": "Start and finish cannot be the same location."}
            )

        return attrs
