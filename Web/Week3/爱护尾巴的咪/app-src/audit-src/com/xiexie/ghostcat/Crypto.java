package com.xiexie.ghostcat;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** Do not use this construction. It is a legacy prefix-MD5 ticket MAC. */
final class Crypto {
    private Crypto() { }

    static byte[] key() {
        return System.getenv("GHOSTCAT_WHISKER").getBytes(StandardCharsets.ISO_8859_1);
    }

    static String md5Hex(byte[] payload) {
        try {
            MessageDigest md5 = MessageDigest.getInstance("MD5");
            md5.update(key());
            md5.update(payload);
            byte[] digest = md5.digest();
            StringBuilder out = new StringBuilder(32);
            for (byte b : digest) out.append(String.format("%02x", b & 0xff));
            return out.toString();
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }

    static boolean equalsHex(String expected, String provided) {
        return MessageDigest.isEqual(expected.getBytes(StandardCharsets.US_ASCII),
                provided.getBytes(StandardCharsets.US_ASCII));
    }
}
