// CC Glue Gun trail recorder (original reimplementation).
// The shader cannot read a parameter at other times, so this script remembers
// Brush Position for every frame it has seen and hands the shader the last
// Time Span seconds as 24 trail points. Played or exported from the start,
// the trail is complete; after a jump it rebuilds as frames are visited.
var seen = {};
var N = 24;

function onFrame(f) {
  var bp = f.params.brushPosition;
  seen[f.frame] = [bp[0], bp[1]];
  var span = Math.max(1, Math.round(f.params.timeSpan * f.fps));
  var pts = [];
  for (var i = 0; i < N; i++) {
    var fr = Math.round(f.frame - span + (span * i) / (N - 1));
    var p = null;
    for (var back = 0; back <= 3 && p === null; back++) {
      if (seen[fr - back] !== undefined) p = seen[fr - back];
    }
    if (p !== null && fr >= 0) pts.push(p);
  }
  var out = { trailCount: pts.length };
  for (var k = 0; k < N; k++) {
    out["trail" + k] = k < pts.length ? pts[k] : [bp[0], bp[1]];
  }
  return out;
}
