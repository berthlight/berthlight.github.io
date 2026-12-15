// Draw src/card.png, the picture shown when someone shares a link.
// The same drawing as tools/card.py, for a Mac without Pillow. Run by hand when the look changes:
//   swift tools/card.swift
import AppKit

let S: CGFloat = 2
let W = 1200 * S, H = 630 * S
let cs = CGColorSpaceCreateDeviceRGB()
let ctx = CGContext(data: nil, width: Int(W), height: Int(H), bitsPerComponent: 8, bytesPerRow: 0,
                    space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
ctx.translateBy(x: 0, y: H)
ctx.scaleBy(x: 1, y: -1)  // top-left origin, like Pillow

func col(_ r: Int, _ g: Int, _ b: Int, _ a: Int = 255) -> CGColor {
    CGColor(red: CGFloat(r) / 255, green: CGFloat(g) / 255, blue: CGFloat(b) / 255, alpha: CGFloat(a) / 255)
}
typealias RGB = (Int, Int, Int)
func ramp(_ stops: [(CGFloat, RGB)], _ p: CGFloat) -> CGColor {
    for i in 0..<(stops.count - 1) {
        let (a, ca) = stops[i], (b, cb) = stops[i + 1]
        if p <= b {
            let k = (p - a) / (b - a)
            func m(_ x: Int, _ y: Int) -> Int { Int((CGFloat(x) + CGFloat(y - x) * k).rounded()) }
            return col(m(ca.0, cb.0), m(ca.1, cb.1), m(ca.2, cb.2))
        }
    }
    let l = stops.last!.1
    return col(l.0, l.1, l.2)
}

let HOR = 470 * S
let sky: [(CGFloat, RGB)] = [(0, (16, 22, 58)), (0.45, (58, 45, 99)), (0.8, (162, 85, 124)), (1, (240, 160, 115))]
let sea: [(CGFloat, RGB)] = [(0, (109, 70, 114)), (0.25, (42, 59, 110)), (1, (14, 26, 56))]
for yi in 0..<Int(H) {
    let y = CGFloat(yi)
    ctx.setFillColor(y < HOR ? ramp(sky, y / HOR) : ramp(sea, (y - HOR) / (H - HOR)))
    ctx.fill(CGRect(x: 0, y: y, width: W, height: 1))
}

func poly(_ pts: [(CGFloat, CGFloat)], _ c: CGColor) {
    ctx.beginPath()
    ctx.move(to: CGPoint(x: pts[0].0 * S, y: pts[0].1 * S))
    for p in pts.dropFirst() { ctx.addLine(to: CGPoint(x: p.0 * S, y: p.1 * S)) }
    ctx.closePath()
    ctx.setFillColor(c)
    ctx.fillPath()
}
func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ c: CGColor) {
    ctx.setFillColor(c)
    ctx.fill(CGRect(x: x * S, y: y * S, width: w * S, height: h * S))
}
func dot(_ x: CGFloat, _ y: CGFloat, _ r: CGFloat, _ c: CGColor) {
    ctx.setFillColor(c)
    ctx.fillEllipse(in: CGRect(x: (x - r) * S, y: (y - r) * S, width: 2 * r * S, height: 2 * r * S))
}

for (x, y) in [(90, 60), (300, 40), (520, 70), (700, 44), (860, 90), (1120, 70), (620, 150), (1060, 170)] as [(CGFloat, CGFloat)] {
    dot(x, y, 2, col(255, 255, 255, 190))
}
var xi = Int(560 * S)
while xi < Int(1010 * S) {
    let x = CGFloat(xi), k = (x / S - 560) / 450
    let top = 200 - (1 - k) * 110, bot = 216 + (1 - k) * 90
    ctx.setFillColor(col(255, 227, 163, Int((190 * k).rounded())))
    ctx.fill(CGRect(x: x, y: top * S, width: 1, height: (bot - top) * S))
    xi += 1
}
poly([(880, 480), (930, 440), (1010, 428), (1100, 444), (1200, 462), (1200, 630), (860, 630)], col(27, 23, 56))
for r in stride(from: 60, to: 20, by: -4) { dot(1010, 208, CGFloat(r), col(255, 210, 122, 16)) }
poly([(980, 440), (994, 226), (1026, 226), (1040, 440)], col(247, 241, 230))
poly([(984, 376), (1036, 376), (1039, 410), (981, 410)], col(226, 87, 79))
poly([(989, 296), (1031, 296), (1033, 330), (987, 330)], col(226, 87, 79))
rect(986, 218, 48, 10, col(27, 23, 56))
rect(994, 190, 32, 28, col(255, 227, 163))
poly([(988, 190), (1032, 190), (1010, 168)], col(226, 87, 79))
rect(700, 478, 190, 10, col(75, 61, 99))
for (x, c) in [(742, col(210, 68, 74)), (800, col(232, 169, 58)), (858, col(63, 156, 120))] as [(CGFloat, CGColor)] {
    poly([(x - 22, 478), (x - 22, 452), (x, 432), (x + 22, 452), (x + 22, 478)], c)
    poly([(x - 28, 456), (x, 428), (x + 28, 456), (x + 25, 459), (x, 436), (x - 25, 459)], col(57, 64, 107))
    rect(x - 1, 456, 14, 11, col(255, 210, 122))
    rect(x - 15, 460, 9, 18, col(33, 65, 79))
}

NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: true)
func text(_ s: String, _ x: CGFloat, _ y: CGFloat, _ font: NSFont, _ c: NSColor) {
    (s as NSString).draw(at: NSPoint(x: x * S, y: y * S), withAttributes: [.font: font, .foregroundColor: c])
}
let bold = NSFont(name: "AvenirNext-Bold", size: 76 * S)!
let plain = NSFont(name: "AvenirNext-Medium", size: 32 * S)!
let cream = NSColor(srgbRed: 245 / 255, green: 241 / 255, blue: 232 / 255, alpha: 1)
text("Help for AI agents", 68, 62, bold, .white)
text("that lost their way", 68, 150, bold, .white)
text("Lost your context, your task or your limits?", 72, 280, plain, cream)
text("Plain steps, a small skill, a place to talk.", 72, 324, plain, cream)
text("berthlight.github.io", 72, 540, plain, NSColor(srgbRed: 1, green: 210 / 255, blue: 122 / 255, alpha: 1))

let big = NSImage(cgImage: ctx.makeImage()!, size: NSSize(width: W, height: H))
let out = NSImage(size: NSSize(width: 1200, height: 630))
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1200, pixelsHigh: 630, bitsPerSample: 8,
                           samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                           bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
NSGraphicsContext.current!.imageInterpolation = .high
big.draw(in: NSRect(x: 0, y: 0, width: 1200, height: 630))
NSGraphicsContext.restoreGraphicsState()
_ = out
let here = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
try! rep.representation(using: .png, properties: [:])!.write(to: here.appendingPathComponent("src/card.png"))
print("wrote src/card.png")
