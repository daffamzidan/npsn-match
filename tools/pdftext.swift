import Foundation
import PDFKit
let args = CommandLine.arguments
guard let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else { print("cannot open"); exit(1) }
let first = Int(args[2])!, last = min(Int(args[3])!, doc.pageCount)
for i in (first-1)..<last {
    print("=====PAGE \(i+1)=====")
    print(doc.page(at: i)?.string ?? "")
}
