# 채점 전용 샌드박스 이미지 (M4).
# 학생 코드는 이 이미지로 만든 일회용 컨테이너 안에서만 컴파일·실행합니다.
# 재현성(NFR-04)을 위해 기반 이미지 버전을 고정합니다.
#
# 패키지 저장소(apt)에 접속하지 않고 만들 수 있도록, gcc·g++·python3가 들어 있는
# 공식 gcc 이미지에 Temurin 이미지의 JDK만 복사합니다.
FROM eclipse-temurin:21.0.5_11-jdk-jammy AS jdk

FROM gcc:14.2.0-bookworm

ENV JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/java/openjdk/bin:$PATH \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TZ=UTC \
    HOME=/tmp

COPY --from=jdk /opt/java/openjdk /opt/java/openjdk

# 권한 없는 전용 사용자. 작업 폴더(/job)만 쓸 수 있습니다.
RUN groupadd --gid 10001 runner \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin runner \
    && mkdir -p /job \
    && chown runner:runner /job \
    && java -version && javac -version && gcc --version && python3 --version

COPY judge.py /opt/judge/judge.py
RUN chmod 0555 /opt/judge/judge.py

USER runner
WORKDIR /job
CMD ["python3", "/opt/judge/judge.py"]
