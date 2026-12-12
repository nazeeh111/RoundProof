// A one-input model for the eight bundled graphs. This never executes a kernel.
// Distances use integers on a 2^-152 grid. The verifier remains authoritative.
const RP = (() => {
  'use strict';
  const LO = 0x38000000, END = 0x38800000, N = END - LO;
  const width = x => x.toString(2).length;
  const abs = x => x < 0n ? -x : x;
  const hex = n => '0x' + n.toString(16).padStart(8,'0');
  const Q = 1n << 76n;

  function parse(text) {
    const s = text.trim();
    if (!/^(?:0x)?[0-9a-f]{8}$/i.test(s)) throw Error('Enter eight hexadecimal digits, for example 380005a4.');
    const bits = parseInt(s,16);
    if (bits < LO || bits >= END) throw Error('Outside RP1. Use 0x38000000 through 0x387fffff.');
    return bits;
  }

  function round(x, precision) {
    const n = abs(x);
    const cut = width(n) - precision;
    if (cut <= 0) return x;
    const unit = 1n << BigInt(cut), half = unit / 2n;
    const last = n / unit, rem = n % unit;
    const up = rem > half || (rem === half && (last & 1n) === 1n);
    return (x < 0n ? -unit : unit) * (last + BigInt(up));
  }

  // Decode exactly from decimal strings, never a JSON double.
  function coeff(encoded) {
    const w = BigInt(encoded);
    const e = Number(w >> 52n & 2047n) - 1023;
    if (e < -8 || e > -1) throw Error('Unsupported coefficient');
    const sig = (1n << 52n) | (w & ((1n << 52n) - 1n));
    return (w >> 63n ? -sig : sig) << BigInt(e + 24);
  }

  function pack(x) {
    const y = abs(round(x,24));
    const len = width(y);
    const fraction = Number(y >> BigInt(len - 24)) - 2**23;
    const exponent = len - 1 - 152 + 127;
    if (exponent <= 0 || exponent >= 255) throw Error('Result outside normal range');
    return (x < 0n ? 2**31 : 0) + exponent * 2**23 + fraction;
  }

  // Independent degree-eight rational interval, including asymmetric cells.
  function reference(m, log) {
    const H = 40320n << 342n;
    let s = 0n, fact = 1n;
    for (let k = 2n; k <= 8n; k++) {
      fact *= k;
      const c = log ? (k % 2n ? -40320n : 40320n) / k : 40320n / fact;
      s += (c * m**k) << (342n - 38n*k);
    }
    let exponent = width(s) - width(H);
    if (s < (H >> BigInt(-exponent))) exponent--;
    let u = H >> BigInt(23 - exponent);
    let q = (s + u/2n) / u;
    if (q === 1n << 24n) { q /= 2n; exponent++; u *= 2n; }
    const radius = 40320n * m**9n;
    const down = q === (1n << 23n) ? u/4n : u/2n;
    if (s - radius <= q*u - down || s + radius >= q*u + u/2n)
      throw Error('The rational enclosure does not resolve this input');
    return (log ? 2**31 : 0) + (127+exponent)*2**23 + Number(q) - 2**23;
  }

  function trace(kernel, bits, hypothetical) {
    if (!Number.isInteger(bits) || bits < LO || bits >= END) throw RangeError('Outside RP1');
    const [isLog, flags, radius, ...encoded] = kernel.graph;
    const r = hypothetical ?? radius;
    if (!Number.isInteger(r) || r < 0 || r > 2047) throw RangeError('Unsupported radius');
    const log = isLog === 1;
    const [a,b,d,e] = encoded.map(coeff);
    const m = BigInt(bits-LO+N), z = m*m, h = log ? -Q/2n : Q/2n;
    function stage(a,b,j) {
      const product = a*m;
      const v = flags & (1<<j) ? product : round(product,53);
      const y = round(v + (b << 38n),53);
      if (y % (1n<<38n)) throw Error('Unexpected intermediate precision');
      return y >> 38n;
    }
    const fast = round(z*stage(a,h,0),53);
    const magnitude = abs(fast);
    const ulp = 1n << BigInt(width(magnitude) - 53);
    const tail = magnitude / ulp % (1n<<29n);
    const bin = Number(tail >> 13n), delta = bin-32768;
    const fallback = Math.abs(delta) <= r;
    const slow = fallback ? round(z * stage(stage(stage(e,d,1),b,2),h,3),53) : null;
    const result = pack(slow ?? fast), cubic = pack(fast);
    const target = reference(m,log);
    let t = Q/2n, factor = h;
    for (let k=3n;k<=7n;k++) {
      t = t*m*(log ? k-1n : 1n)/(k<<38n);
      factor += log && !(k%2n) ? -t : t;
    }
    const error = abs(abs(factor)*z-magnitude) + 16n*z;
    const distance = abs(tail - (1n<<28n))*ulp;
    const risk = error >= distance;
    if (pack((factor-16n)*z) !== target || pack((factor+16n)*z) !== target)
      throw Error('Independent enclosures disagree');
    const mismatch = result !== target;
    if (r === radius && (mismatch || (risk && !fallback))) throw Error('Bundled graph disagrees with the reference');
    return {bits,bin,delta,cubic,fallback,result,target,risk,mismatch,radius,r,
      simulated:r!==radius, riskMiss:risk && !fallback,
      input:Number(m) * 2**-38, tail:Number(tail), block:Math.floor((bits-LO)/2**18),
      distance:Number(distance/ulp), error:Number((error+ulp-1n)/ulp)};
  }
  return {LO, END, N, parse, hex, trace, round};
})();
if (typeof module !== 'undefined') module.exports = RP;
