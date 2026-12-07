FROM openjdk:8u222-slim-buster AS builder

ARG TOMCAT_VERSION=9.0.30
ENV CATALINA_HOME=/opt/tomcat

ADD https://archive.apache.org/dist/tomcat/tomcat-9/v${TOMCAT_VERSION}/bin/apache-tomcat-${TOMCAT_VERSION}.tar.gz /tmp/tomcat.tar.gz
RUN mkdir -p /opt && tar -xzf /tmp/tomcat.tar.gz -C /opt && \
    mv /opt/apache-tomcat-${TOMCAT_VERSION} ${CATALINA_HOME} && \
    rm /tmp/tomcat.tar.gz

# Sources exist only in this disposable build stage. They never reach a
# final-image layer, so docker save cannot recover the Java source files.
COPY app-src /build/app-src
RUN mkdir -p /build/classes /build/audit-classes /build/web/WEB-INF/classes /build/web/WEB-INF/lib && \
    javac -encoding UTF-8 -cp ${CATALINA_HOME}/lib/servlet-api.jar \
      -d /build/classes $(find /build/app-src/java -name '*.java') && \
    javac -encoding UTF-8 -cp ${CATALINA_HOME}/lib/servlet-api.jar \
      -d /build/audit-classes $(find /build/app-src/audit-src -name '*.java') && \
    cp -r /build/classes/* /build/web/WEB-INF/classes/ && \
    cp /build/app-src/web/index.html /build/web/index.html && \
    cp /build/app-src/web/WEB-INF/web.xml /build/web/WEB-INF/web.xml && \
    jar cf /build/web/WEB-INF/lib/ghost-cat-audit.jar -C /build/audit-classes . && \
    jar cf /build/ROOT.war -C /build/web .

FROM openjdk:8u222-slim-buster

ARG TOMCAT_VERSION=9.0.30
ENV CATALINA_HOME=/opt/tomcat \
    CATALINA_BASE=/opt/tomcat \
    PATH=/opt/tomcat/bin:$PATH \
    JAVA_OPTS=-Dfile.encoding=UTF-8

# Tomcat 9.0.30 is intentionally pinned: its AJP connector preserves the
# legacy include-attribute behavior required by this CTF challenge.
ADD https://archive.apache.org/dist/tomcat/tomcat-9/v${TOMCAT_VERSION}/bin/apache-tomcat-${TOMCAT_VERSION}.tar.gz /tmp/tomcat.tar.gz
RUN mkdir -p /opt && tar -xzf /tmp/tomcat.tar.gz -C /opt && \
    mv /opt/apache-tomcat-${TOMCAT_VERSION} ${CATALINA_HOME} && \
    rm /tmp/tomcat.tar.gz && \
    useradd --system --home ${CATALINA_HOME} --shell /usr/sbin/nologin ghostcat && \
    rm -rf ${CATALINA_HOME}/webapps/*

COPY conf/server.xml ${CATALINA_HOME}/conf/server.xml
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
COPY --from=builder /build/ROOT.war ${CATALINA_HOME}/webapps/ROOT.war

RUN chown -R ghostcat:ghostcat ${CATALINA_HOME} /usr/local/bin/docker-entrypoint.sh && \
    chmod 0555 /usr/local/bin/docker-entrypoint.sh

USER ghostcat
EXPOSE 8080 8009
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
