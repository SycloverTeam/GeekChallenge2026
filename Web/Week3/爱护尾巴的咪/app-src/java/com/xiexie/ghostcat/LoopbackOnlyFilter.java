package com.xiexie.ghostcat;

import javax.servlet.*;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;

public class LoopbackOnlyFilter implements Filter {
    @Override
    public void doFilter(ServletRequest raw, ServletResponse output, FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request = (HttpServletRequest) raw;
        if (!"127.0.0.1".equals(request.getRemoteAddr())) {
            ((HttpServletResponse) output).sendError(404);
            return;
        }
        chain.doFilter(raw, output);
    }
}
