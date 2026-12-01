import CoreGraphics
import CoreImage
import Foundation

/// A pairing code `crate swipe pair` made, for one phone with its cap (U993, U1011).
public struct PairingCode: Equatable, Sendable {
    /// Eight digits, as the verb returned them.
    public let code: String
    /// When the code stops working, as the verb said it.
    public let expires: String
    public let cap: String

    /// The code as the phone's form shows it, in two fours.
    public var shown: String { "\(code.prefix(4)) \(code.suffix(4))" }

    /// What the QR code carries: the code alone. A web address would open the
    /// browser, not the phone app added to the home screen, which keeps its
    /// own pairing apart from the browser's, so the person reads or copies the
    /// digits into the app's form.
    public var payload: String { code }

    /// Read the envelope's `data`.
    public static func decode(_ data: JSONValue) throws -> PairingCode {
        let summary = try data.required("summary", in: "the envelope's data")
        let code = try summary.text("code", in: "the summary")
        guard code.count == 8, code.allSatisfy({ $0.isASCII && $0.isNumber }) else {
            throw ShapeError(message: "the code is not eight digits")
        }
        return PairingCode(
            code: code,
            expires: try summary.text("expires", in: "the summary"),
            cap: try summary.text("cap", in: "the summary"))
    }

    /// What a run of `crate swipe pair` came to.
    public static func loaded(_ result: VerbResult) -> Loaded<PairingCode> {
        switch SwipeVerbs.data(result, verb: "swipe pair") {
        case .failure(let problem):
            return .problem(problem.message)
        case .success(let data):
            do {
                return .value(try decode(data))
            } catch let error as ShapeError {
                return .problem("crate swipe pair printed what this app cannot read: \(error.message)")
            } catch {
                return .problem("crate swipe pair could not be read: \(error)")
            }
        }
    }
}

public enum PairingQR {
    /// `payload` as a QR code, each module `scale` pixels square, with the
    /// generator's quiet zone; nil only if CoreImage made nothing.
    public static func image(_ payload: String, scale: CGFloat = 10) -> CGImage? {
        guard let filter = CIFilter(name: "CIQRCodeGenerator") else { return nil }
        filter.setValue(Data(payload.utf8), forKey: "inputMessage")
        filter.setValue("M", forKey: "inputCorrectionLevel")
        guard let output = filter.outputImage?.transformed(by: CGAffineTransform(scaleX: scale, y: scale)) else {
            return nil
        }
        return CIContext().createCGImage(output, from: output.extent)
    }
}
