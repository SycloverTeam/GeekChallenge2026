package com.xiexie.ghostcat;

import javax.servlet.*;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;

/** Legacy audit copy: AJP was assumed to be an internal connector. */
public class LoopbackOnlyFilter implements Filter {
    @Override
    public void doFilter(ServletRequest raw, ServletResponse output, FilterChain chain)
            throws IOException, ServletException {
        if (!"127.0.0.1".equals(((HttpServletRequest) raw).getRemoteAddr())) {
            ((HttpServletResponse) output).sendError(404);
            return;
        }
        chain.doFilter(raw, output);
    }
}
