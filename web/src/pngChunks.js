// @ts-check
/**
 * Low-level binary PNG chunk parser, writer, and CRC-32 engine for browsers.
 * Binary-compatible with src/polyglot_png/png_chunks.py.
 */
(function (global) {
  "use strict";

  const PNG_SIGNATURE = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const MAX_CHUNK_LENGTH = 0x7fffffff;
  const STRIPPABLE_TYPES = new Set(["tEXt", "zTXt", "iTXt", "eXIf", "tIME"]);
  const COLOR_TYPES = {
    0: "Grayscale",
    2: "RGB",
    3: "Indexed",
    4: "Grayscale+Alpha",
    6: "RGBA",
  };

  // Precomputed IEEE 802.3 CRC-32 table
  const CRC_TABLE = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    CRC_TABLE[n] = c >>> 0;
  }

  /**
   * @param {Uint8Array} typeBytes
   * @param {Uint8Array} dataBytes
   * @returns {number}
   */
  function calculateCrc(typeBytes, dataBytes) {
    let crc = 0xffffffff;
    for (let i = 0; i < typeBytes.length; i++) {
      crc = CRC_TABLE[(crc ^ typeBytes[i]) & 0xff] ^ (crc >>> 8);
    }
    for (let i = 0; i < dataBytes.length; i++) {
      crc = CRC_TABLE[(crc ^ dataBytes[i]) & 0xff] ^ (crc >>> 8);
    }
    return (crc ^ 0xffffffff) >>> 0;
  }

  /** @param {string} str */
  function asciiToBytes(str) {
    const out = new Uint8Array(str.length);
    for (let i = 0; i < str.length; i++) {
      out[i] = str.charCodeAt(i) & 0xff;
    }
    return out;
  }

  /** @param {Uint8Array} bytes */
  function bytesToLatin1(bytes) {
    let out = "";
    for (let i = 0; i < bytes.length; i++) {
      out += String.fromCharCode(bytes[i]);
    }
    return out;
  }

  /** @param {Uint8Array} typeBytes */
  function validateChunkType(typeBytes) {
    if (typeBytes.length !== 4) {
      throw new Error("Chunk type must be exactly 4 bytes.");
    }
    for (let i = 0; i < 4; i++) {
      const b = typeBytes[i];
      if (!((b >= 65 && b <= 90) || (b >= 97 && b <= 122))) {
        throw new Error("Chunk type must contain only ASCII letters.");
      }
    }
  }

  /** @param {Uint8Array} raw */
  function validateSignature(raw) {
    if (raw.length < 8) {
      throw new Error("Invalid PNG signature (file too short).");
    }
    for (let i = 0; i < 8; i++) {
      if (raw[i] !== PNG_SIGNATURE[i]) {
        throw new Error("Invalid PNG signature.");
      }
    }
  }

  /**
   * @param {string} typeName
   * @param {Uint8Array} data
   */
  function createChunk(typeName, data) {
    const typeBytes = asciiToBytes(typeName);
    validateChunkType(typeBytes);
    if (data.length > MAX_CHUNK_LENGTH) {
      throw new Error("Chunk data exceeds PNG maximum length.");
    }
    return {
      type: typeName,
      typeBytes,
      data,
      crc: calculateCrc(typeBytes, data),
      offset: 0,
    };
  }

  /**
   * @param {Uint8Array} raw
   * @param {boolean} [verifyCrc=true]
   * @param {boolean} [allowTrailingZip=true]
   */
  function parseChunks(raw, verifyCrc = true, allowTrailingZip = true) {
    validateSignature(raw);
    const view = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
    const chunks = [];
    let offset = 8;
    let foundIend = false;

    while (offset < raw.length) {
      if (offset + 8 > raw.length) {
        throw new Error(`Truncated chunk header at byte offset ${offset}.`);
      }
      const length = view.getUint32(offset, false);
      if (length > MAX_CHUNK_LENGTH) {
        throw new Error(`Invalid chunk length ${length} at offset ${offset}.`);
      }
      const typeBytes = raw.subarray(offset + 4, offset + 8);
      validateChunkType(typeBytes);
      const type = bytesToLatin1(typeBytes);

      const dataStart = offset + 8;
      const dataEnd = dataStart + length;
      const crcEnd = dataEnd + 4;
      if (crcEnd > raw.length) {
        throw new Error(`Truncated ${type} chunk at offset ${offset}.`);
      }

      const data = raw.slice(dataStart, dataEnd);
      const storedCrc = view.getUint32(dataEnd, false);
      const expectedCrc = calculateCrc(typeBytes, data);
      if (verifyCrc && storedCrc !== expectedCrc) {
        throw new Error(
          `CRC mismatch in ${type} chunk: stored=0x${storedCrc.toString(16)}, expected=0x${expectedCrc.toString(16)}.`
        );
      }

      chunks.push({
        type,
        typeBytes: new Uint8Array(typeBytes),
        data,
        crc: storedCrc,
        crcValid: storedCrc === expectedCrc,
        offset,
      });

      offset = crcEnd;
      if (type === "IEND") {
        if (length !== 0) {
          throw new Error(`IEND chunk must have length 0, got ${length}.`);
        }
        if (offset !== raw.length) {
          const isZip =
            allowTrailingZip &&
            offset + 4 <= raw.length &&
            raw[offset] === 0x50 &&
            raw[offset + 1] === 0x4b &&
            raw[offset + 2] === 0x03 &&
            raw[offset + 3] === 0x04;
          if (!isZip) {
            throw new Error(`Unexpected ${raw.length - offset} trailing byte(s) after IEND.`);
          }
        }
        foundIend = true;
        break;
      }
    }

    if (chunks.length === 0 || chunks[0].type !== "IHDR") {
      throw new Error("PNG must begin with an IHDR chunk.");
    }
    if (!foundIend) {
      throw new Error("PNG is missing required IEND chunk.");
    }
    return chunks;
  }

  /** @param {Array<{type: string, data: Uint8Array}>} chunks */
  function buildPng(chunks) {
    const body = [];
    for (const chunk of chunks) {
      if (chunk.type === "IEND") {
        if (chunk.data.length !== 0) {
          throw new Error("IEND chunk must have empty data.");
        }
        continue;
      }
      body.push(createChunk(chunk.type, chunk.data));
    }
    if (body.length === 0 || body[0].type !== "IHDR") {
      throw new Error("PNG must begin with an IHDR chunk.");
    }
    const iend = createChunk("IEND", new Uint8Array(0));
    const ordered = [...body, iend];

    let totalLen = PNG_SIGNATURE.length;
    for (const c of ordered) {
      totalLen += 12 + c.data.length;
    }

    const out = new Uint8Array(totalLen);
    const view = new DataView(out.buffer);
    out.set(PNG_SIGNATURE, 0);
    let pos = 8;

    for (const c of ordered) {
      view.setUint32(pos, c.data.length, false);
      out.set(c.typeBytes, pos + 4);
      out.set(c.data, pos + 8);
      view.setUint32(pos + 8 + c.data.length, c.crc, false);
      pos += 12 + c.data.length;
    }
    return out;
  }

  /**
   * @param {Array<{type: string, data: Uint8Array}>} chunks
   * @param {{type: string, data: Uint8Array}} newChunk
   */
  function insertChunkBeforeIend(chunks, newChunk) {
    if (newChunk.type === "IHDR" || newChunk.type === "IEND") {
      throw new Error(`Cannot insert ${newChunk.type} before IEND.`);
    }
    const body = chunks.filter((c) => c.type !== "IEND");
    if (body.length === 0 || body[0].type !== "IHDR") {
      throw new Error("Chunk list must begin with an IHDR chunk.");
    }
    return [...body, createChunk(newChunk.type, newChunk.data), createChunk("IEND", new Uint8Array(0))];
  }

  /** @param {Array<{type: string, data: Uint8Array}>} chunks */
  function stripMetadataChunks(chunks) {
    return chunks.filter((c) => !STRIPPABLE_TYPES.has(c.type));
  }

  /**
   * @param {string} keyword
   * @param {Uint8Array} textBytes
   */
  function makeTextChunk(keyword, textBytes) {
    if (!keyword || keyword.length > 79) {
      throw new Error("tEXt keyword length must be 1..79 bytes.");
    }
    for (let i = 0; i < textBytes.length; i++) {
      if (textBytes[i] === 0) {
        throw new Error("tEXt chunk payload must not contain NUL bytes.");
      }
    }
    const kwBytes = asciiToBytes(keyword);
    const data = new Uint8Array(kwBytes.length + 1 + textBytes.length);
    data.set(kwBytes, 0);
    data[kwBytes.length] = 0;
    data.set(textBytes, kwBytes.length + 1);
    return createChunk("tEXt", data);
  }

  /** @param {{type: string, data: Uint8Array}} chunk */
  function parseTextChunk(chunk) {
    if (chunk.type !== "tEXt") {
      throw new Error(`Expected tEXt chunk, got ${chunk.type}.`);
    }
    const sep = chunk.data.indexOf(0);
    if (sep <= 0) {
      throw new Error("Malformed tEXt chunk: missing keyword NUL separator.");
    }
    return {
      keyword: bytesToLatin1(chunk.data.subarray(0, sep)),
      textBytes: chunk.data.subarray(sep + 1),
    };
  }

  /** @param {{type: string, data: Uint8Array}} chunk */
  function parseIhdr(chunk) {
    if (chunk.type !== "IHDR" || chunk.data.length !== 13) {
      throw new Error("Invalid IHDR chunk.");
    }
    const view = new DataView(chunk.data.buffer, chunk.data.byteOffset, chunk.data.byteLength);
    const width = view.getUint32(0, false);
    const height = view.getUint32(4, false);
    const bitDepth = view.getUint8(8);
    const colorType = view.getUint8(9);
    return {
      width,
      height,
      bitDepth,
      colorType,
      colorTypeName: COLOR_TYPES[colorType] || `Unknown(${colorType})`,
    };
  }

  global.PolyglotPng = global.PolyglotPng || {};
  global.PolyglotPng.chunks = {
    PNG_SIGNATURE,
    calculateCrc,
    asciiToBytes,
    bytesToLatin1,
    validateSignature,
    createChunk,
    parseChunks,
    buildPng,
    insertChunkBeforeIend,
    stripMetadataChunks,
    makeTextChunk,
    parseTextChunk,
    parseIhdr,
  };
})(window);
