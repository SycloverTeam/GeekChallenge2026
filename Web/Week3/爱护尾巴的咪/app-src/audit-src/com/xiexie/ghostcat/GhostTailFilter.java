package com.xiexie.ghostcat;

import javax.servlet.*;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;

/** Legacy audit copy. GHOSTCAT_WHISKER is an environment value and is 16 bytes. */
public class GhostTailFilter implements Filter {
    private void notFound(HttpServletResponse response) throws IOException {
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }

    public void doFilter(ServletRequest raw, ServletResponse output, FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request = (HttpServletRequest) raw;
        String tailMark = (String) request.getAttribute("ghostcat.tail");
        String purrMark = (String) request.getAttribute("ghostcat.purr");
        if (tailMark == null || purrMark == null) {
            notFound((HttpServletResponse) output);
            return;
        }
        try {
            byte[] tail = Base64.getDecoder().decode(tailMark);
            if (!Crypto.equalsHex(Crypto.md5Hex(tail), purrMark)) {
                notFound((HttpServletResponse) output);
                return;
            }
            if (!"awake".equals(readTail(tail).get("mood"))) {
                notFound((HttpServletResponse) output);
                return;
            }
        } catch (IllegalArgumentException error) {
            notFound((HttpServletResponse) output);
            return;
        }
        chain.doFilter(raw, output);
    }

    private Map<String, String> readTail(byte[] raw) {
        Map<String, String> values = new LinkedHashMap<>();
        for (String item : new String(raw, StandardCharsets.ISO_8859_1).split("&")) {
            String[] pair = item.split("=", 2);
            if (pair.length == 2) values.put(pair[0], pair[1]); // later mood wins
        }
        return values;
    }
}
