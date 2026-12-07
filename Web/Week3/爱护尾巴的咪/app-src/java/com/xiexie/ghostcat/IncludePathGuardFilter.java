package com.xiexie.ghostcat;

import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.FilterConfig;
import javax.servlet.ServletException;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;

/**
 * Keep the intentional Ghostcat include primitive inside WEB-INF.  Old
 * Tomcat versions otherwise turn malformed include paths into noisy 500s.
 */
public class IncludePathGuardFilter implements Filter {
    private static final String INCLUDE_REQUEST_URI = "javax.servlet.include.request_uri";
    private static final String INCLUDE_PATH_INFO = "javax.servlet.include.path_info";
    private static final String INCLUDE_SERVLET_PATH = "javax.servlet.include.servlet_path";

    private static boolean safeTarget(Object value) {
        if (!(value instanceof String)) return false;
        String path = (String) value;
        return path.startsWith("/WEB-INF/")
                && !path.contains("..")
                && path.indexOf('\\') < 0
                && path.indexOf('\u0000') < 0;
    }

    @Override
    public void init(FilterConfig config) { }

    @Override
    public void doFilter(ServletRequest request, ServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        Object includeUri = request.getAttribute(INCLUDE_REQUEST_URI);
        Object includeInfo = request.getAttribute(INCLUDE_PATH_INFO);
        Object includeServlet = request.getAttribute(INCLUDE_SERVLET_PATH);
        boolean isIncludeAttempt = includeUri != null || includeInfo != null || includeServlet != null;

        if (isIncludeAttempt && (!safeTarget(includeUri) || !safeTarget(includeInfo)
                || !"/".equals(includeServlet))) {
            ((HttpServletResponse) response).sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }
        chain.doFilter(request, response);
    }

    @Override
    public void destroy() { }
}
