package com.xiexie.ghostcat;

import javax.servlet.*;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;

/** Audit copy: only WEB-INF resources are valid Ghostcat include targets. */
public class IncludePathGuardFilter implements Filter {
    private static boolean safeTarget(Object value) {
        if (!(value instanceof String)) return false;
        String path = (String) value;
        return path.startsWith("/WEB-INF/") && !path.contains("..")
                && path.indexOf('\\') < 0 && path.indexOf('\u0000') < 0;
    }

    public void doFilter(ServletRequest request, ServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        Object uri = request.getAttribute("javax.servlet.include.request_uri");
        Object info = request.getAttribute("javax.servlet.include.path_info");
        Object servlet = request.getAttribute("javax.servlet.include.servlet_path");
        if ((uri != null || info != null || servlet != null)
                && (!safeTarget(uri) || !safeTarget(info) || !"/".equals(servlet))) {
            ((HttpServletResponse) response).sendError(404);
            return;
        }
        chain.doFilter(request, response);
    }
}
