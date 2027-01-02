// Offline macOS encoder. Decode the oriented pixels, then draw onto a fresh
// opaque sRGB canvas. Never copy a source property dictionary to the output.
import Foundation
import ImageIO
import CoreGraphics
import UniformTypeIdentifiers

struct Job: Decodable {
    let source: String
    let folder: String
    let needsCover: Bool?
}

func render(_ job: Job) -> Bool {
    guard let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: job.source) as CFURL, nil),
          let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [String: Any],
          let width = props[kCGImagePropertyPixelWidth as String] as? Int,
          let height = props[kCGImagePropertyPixelHeight as String] as? Int,
          width > 0, height > 0, let space = CGColorSpace(name: CGColorSpace.sRGB)
    else { return false }
    let settings: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: min(max(width, height), 2400)
    ]
    guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, settings as CFDictionary)
    else { return false }
    let long = max(image.width, image.height)
    var previous: (size: Int, url: URL)?
    let bytes = (try? URL(fileURLWithPath: job.source).resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? 0
    for (name, limit, quality) in [("src", 2400, 0.77), ("cover", 1280, 0.72), ("thumb", 480, 0.60)] {
        if name == "cover" && job.needsCover == false { continue }
        let file = URL(fileURLWithPath: job.folder).appendingPathComponent(name + ".jpg")
        // Small originals can use the same object for multiple display sizes.
        if let old = previous, old.size == min(long, limit) {
            do { try FileManager.default.copyItem(at: old.url, to: file) }
            catch { return false }
            continue
        }
        let scale = min(1.0, Double(limit) / Double(long))
        let w = max(1, Int((Double(image.width) * scale).rounded()))
        let h = max(1, Int((Double(image.height) * scale).rounded()))
        guard let canvas = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8,
                                     bytesPerRow: 0, space: space,
                                     bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)
        else { return false }
        let rect = CGRect(x: 0, y: 0, width: w, height: h)
        canvas.setFillColor(red: 1, green: 1, blue: 1, alpha: 1)
        canvas.fill(rect)
        canvas.interpolationQuality = .high
        canvas.draw(image, in: rect)
        guard let output = canvas.makeImage() else { return false }
        // Avoid bloating pictures that were already compressed. Keep a quality floor.
        let target = max(32000, min(Int(Double(bytes) * 0.85), w * h / 5))
        var q = quality
        while true {
            let buffer = NSMutableData()
            guard let dest = CGImageDestinationCreateWithData(buffer, UTType.jpeg.identifier as CFString, 1, nil)
            else { return false }
            CGImageDestinationAddImage(dest, output, [kCGImageDestinationLossyCompressionQuality: q] as CFDictionary)
            if !CGImageDestinationFinalize(dest) { return false }
            if buffer.length <= target || q <= 0.56 {
                guard buffer.write(to: file, atomically: true) else { return false }
                break
            }
            q = max(0.56, q - 0.11)
        }
        previous = (min(long, limit), file)
    }
    return true
}

let jobs = try JSONDecoder().decode([Job].self, from: FileHandle.standardInput.readDataToEndOfFile())
// Keep the number of full-size images in memory bounded, including on large Macs.
let workers = min(4, jobs.count)
let results = jobs.map { _ in ResultSlot() }
final class ResultSlot {
    var ok = false
}
DispatchQueue.concurrentPerform(iterations: workers) { worker in
    for i in stride(from: worker, to: jobs.count, by: workers) {
        results[i].ok = autoreleasepool { render(jobs[i]) }
    }
}
FileHandle.standardOutput.write(try JSONEncoder().encode(results.map { $0.ok }))
