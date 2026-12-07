直接访问/admin/flag会403
payload
```
http://localhost:18087/admin/flag;.css
http://localhost:18087/admin;/flag
/admin;foo/flag
```
## 原理
Servlet 规范里，`;` 之后到下一个 `/` 之前的内容是 **path parameter（矩阵变量）**，不参与资源定位。但在整条请求链路上，不同组件对它的处理并不一致：

|组件|拿到的路径|是否去分号|
|---|---|---|
|Tomcat `request.getRequestURI()`|`/admin;foo/flag`（原样保留）|否|
|自定义 Filter / `AntPathRequestMatcher`|`/admin;foo/flag`|否|
|Spring MVC `UrlPathHelper`|`/admin/flag`|**是**（`removeSemicolonContent=true`，默认值）|

也就是：
```
客户端: /admin;foo/flag
   │
   ├─ Filter 看 getRequestURI() → "/admin;foo/flag" → 不匹配 /admin/** → 放行
   │
   └─ DispatcherServlet 看 lookupPath → "/admin/flag" → 命中 AdminController → 返回 flag
```
这样就绕过了。


