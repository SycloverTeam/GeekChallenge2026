package com.ctf;

import org.springframework.core.annotation.Order;
import javax.servlet.*;
import javax.servlet.annotation.WebFilter;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.net.URLDecoder;

@WebFilter(urlPatterns = "/*")
@Order(1)
public class SecurityFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request, ServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        
        HttpServletRequest req = (HttpServletRequest) request;
        HttpServletResponse res = (HttpServletResponse) response;
        
        // 获取原始 URI
        String rawUri = req.getRequestURI();
        
        try {
            // 【新增补丁 1】：阻断方法 3 (URL编码)。在匹配前手动进行一次 URL 解码
            String uri = URLDecoder.decode(rawUri, "UTF-8");
            
            // 【新增补丁 2】：阻断方法 2 (多斜杠)。将连续的多个斜杠替换为单个斜杠
            uri = uri.replaceAll("/+", "/");

            // 1. 静态资源白名单放行 
            // （预期解方法 4：/admin/flag;.css 带有 .css，在这里被放行）
            if (uri.endsWith(".css") || uri.endsWith(".js") || uri.endsWith(".png") || uri.endsWith(".ico")) {
                chain.doFilter(request, response);
                return;
            }

            // 2. 后台管理接口鉴权拦截
            // （预期解方法 1：/admin;/flag 被解码和消斜杠后，依然是 /admin;/flag，
            //  它不以 "/admin/" 开头，所以不会被这里拦截，最后交由 Spring 截断分号并命中）
            if (uri.startsWith("/admin/")) {
                res.setStatus(401);
                res.setContentType("application/json;charset=UTF-8");
                res.getWriter().write("{\"status\": \"error\", \"message\": \"Unauthorized access\"}");
                return;
            }

            chain.doFilter(request, response);
            
        } catch (Exception e) {
            // 防止恶意编码导致的异常
            res.setStatus(400);
            res.getWriter().write("Bad Request");
        }
    }
}