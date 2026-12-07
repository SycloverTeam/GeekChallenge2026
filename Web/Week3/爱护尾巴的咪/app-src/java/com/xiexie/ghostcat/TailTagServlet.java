package com.xiexie.ghostcat;

import javax.servlet.annotation.WebServlet;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

@WebServlet("/tail-tag")
public class TailTagServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws IOException {
        byte[] tail = "cat=stray&mood=sleeping".getBytes(StandardCharsets.ISO_8859_1);
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().printf("{\"tail\":\"%s\",\"purr\":\"%s\",\"note\":\"a cold mark was left on the tail\"}",
                Base64.getEncoder().encodeToString(tail), Crypto.md5Hex(tail));
    }
}
