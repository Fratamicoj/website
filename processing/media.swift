// Used locally on macOS. Read timestamps and GPS without importing into Photos.
import Foundation
import ImageIO
import AVFoundation
import AppKit
import UniformTypeIdentifiers

if CommandLine.arguments.contains("--pick") {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let box = NSOpenPanel()
    box.title = "Fratamico Adventures"
    box.message = "Select a folder of GPS tracks or individual exports, tracks, photos, videos, and captions. Originals stay where they are."
    box.allowsMultipleSelection = true
    box.canChooseDirectories = true
    app.activate(ignoringOtherApps: true)
    let paths = box.runModal() == .OK ? box.urls.map { $0.path } : []
    FileHandle.standardOutput.write(try JSONEncoder().encode(paths))
    exit(0)
}

func inspect(_ pair: [String]) -> [String: Any] {
    let file = URL(fileURLWithPath: pair[0])
    var result = [String: Any]()
    if ["mp4","mov","webm","m4v"].contains(file.pathExtension.lowercased()) {
        let asset = AVURLAsset(url: file)
        for item in asset.commonMetadata {
            if item.commonKey == .commonKeyCreationDate {
                if let d = item.dateValue { result["time"] = ISO8601DateFormatter().string(from: d) }
                else { result["time"] = item.stringValue }
            }
            if item.commonKey == .commonKeyLocation { result["gps"] = item.stringValue }
            if item.commonKey == .commonKeyDescription { result["caption"] = item.stringValue }
        }
        return result
    }
    guard let src = CGImageSourceCreateWithURL(file as CFURL, nil),
          let meta = CGImageSourceCopyPropertiesAtIndex(src,0,nil) as? [String:Any] else {
        return ["warning":"Cannot read image metadata"]
    }
    let exif = meta["{Exif}"] as? [String:Any] ?? [:]
    let tiff = meta["{TIFF}"] as? [String:Any] ?? [:]
    let iptc = meta["{IPTC}"] as? [String:Any] ?? [:]
    result["caption"] = iptc["Caption/Abstract"] as? String ?? tiff["ImageDescription"] as? String
    if let date = exif["DateTimeOriginal"] as? String {
        result["time"] = date + (exif["OffsetTimeOriginal"] as? String ?? "")
    }
    if let gps = meta["{GPS}"] as? [String:Any] {
        if let lat = gps["Latitude"] as? Double, let lon = gps["Longitude"] as? Double {
            result["lat"] = abs(lat) * ((gps["LatitudeRef"] as? String) == "S" ? -1 : 1)
            result["lon"] = abs(lon) * ((gps["LongitudeRef"] as? String) == "W" ? -1 : 1)
        }
        if let date = gps["DateStamp"] as? String, let time = gps["TimeStamp"] as? String, time.count >= 8 {
            result["time"] = date + "T" + String(time.prefix(8)) + "Z"
        }
    }
    // Use a smaller preview image. Do not write the original metadata to it.
    let target = URL(fileURLWithPath: pair[1])
    let settings = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                    kCGImageSourceThumbnailMaxPixelSize: 1800,
                    kCGImageSourceCreateThumbnailWithTransform: true] as CFDictionary
    if !FileManager.default.fileExists(atPath:target.path),
       let image = CGImageSourceCreateThumbnailAtIndex(src,0,settings),
       let out = CGImageDestinationCreateWithURL(target as CFURL,UTType.jpeg.identifier as CFString,1,nil) {
        CGImageDestinationAddImage(out,image,[kCGImageDestinationLossyCompressionQuality:0.85] as CFDictionary)
        if !CGImageDestinationFinalize(out) { try? FileManager.default.removeItem(at:target) }
    }
    return result
}

let jobs = try JSONDecoder().decode([[String]].self,from:FileHandle.standardInput.readDataToEndOfFile())
let rows = jobs.map { job in autoreleasepool { inspect(job) } }
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:rows))
