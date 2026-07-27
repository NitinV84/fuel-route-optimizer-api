from rest_framework import serializers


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
            return {
                "type": "coords",
                "lat": nested.validated_data["lat"],
                "lng": nested.validated_data["lng"],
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
        return attrs
