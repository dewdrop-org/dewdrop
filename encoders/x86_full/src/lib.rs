//! Table-backed x86 instruction encoding for callers selecting explicit forms.
use iced_x86::Encoder;
pub use iced_x86::{Code, IcedError, Instruction, MemoryOperand, OpCodeInfo, Register};

pub struct Writer {
    encoder: Encoder,
    bitness: u32,
}

impl Writer {
    pub fn new(bitness: u32) -> Result<Self, IcedError> {
        Ok(Self {
            encoder: Encoder::try_new(bitness)?,
            bitness,
        })
    }

    /// Append one instruction at the requested IP, which is used for relative
    /// branches and RIP-relative memory. The output is unchanged on failure.
    pub fn write(
        &mut self,
        instruction: &Instruction,
        ip: u64,
        output: &mut Vec<u8>,
    ) -> Result<usize, IcedError> {
        let result = self.encoder.encode(instruction, ip);
        let mut encoded = self.encoder.take_buffer();
        if let Ok(size) = result {
            output.extend_from_slice(&encoded[..size]);
        }
        encoded.clear();
        self.encoder.set_buffer(encoded);
        result
    }

    pub fn forms(&self) -> impl Iterator<Item = Code> + '_ {
        Code::values().filter(move |code| {
            let info = code.op_code();
            info.is_instruction() && info.is_available_in_mode(self.bitness)
        })
    }
}
