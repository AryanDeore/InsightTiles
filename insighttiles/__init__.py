"""InsightTiles insight-generation package.

Exposes the four-stage pipeline that turns verbatim evidence records into
candidate insight cards. See `insighttiles.pipeline` for the public entry
points.
"""

from insighttiles import pipeline

__all__ = ["pipeline"]
