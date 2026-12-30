#!/usr/bin/env bash
# Instructor Part Code: PENDING — replace when assigned.

set -euo pipefail

echo "========== STEP 1: JAVA =========="

export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version

echo "========== STEP 2: INSTALL SSH =========="

sudo apt-get update
sudo apt-get install -y openssh-client openssh-server wget curl

sudo service ssh start

mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

# GitHub Codespaces SSH daemon listens on port 2222.
if grep -q '^Host localhost$' "$HOME/.ssh/config" 2>/dev/null; then
    if ! grep -A5 '^Host localhost$' "$HOME/.ssh/config" | grep -q 'Port 2222'; then
        sed -i '/^Host localhost$/a\    Port 2222' "$HOME/.ssh/config"
    fi
else
    cat >> "$HOME/.ssh/config" <<'EOF'

Host localhost
    Port 2222
    StrictHostKeyChecking no
    UserKnownHostsFile=/dev/null
EOF
fi

if [ ! -f "$HOME/.ssh/id_rsa" ]; then
    ssh-keygen -t rsa -P "" -f "$HOME/.ssh/id_rsa"
fi

touch "$HOME/.ssh/authorized_keys"
cat "$HOME/.ssh/id_rsa.pub" >> "$HOME/.ssh/authorized_keys"
sort -u "$HOME/.ssh/authorized_keys" -o "$HOME/.ssh/authorized_keys"

chmod 600 "$HOME/.ssh/authorized_keys"
ssh-keyscan -p 2222 -H localhost >> "$HOME/.ssh/known_hosts" 2>/dev/null || true

echo "Testing SSH localhost..."
ssh -p 2222 -o StrictHostKeyChecking=no localhost "echo SSH_LOCALHOST_OK"

echo "========== STEP 3: DOWNLOAD HADOOP 3.4.1 =========="

cd "$HOME"

if [ ! -d "$HOME/hadoop-3.4.1" ]; then
    wget -c \
      https://archive.apache.org/dist/hadoop/common/hadoop-3.4.1/hadoop-3.4.1.tar.gz

    tar -xzf hadoop-3.4.1.tar.gz
fi

export HADOOP_HOME="$HOME/hadoop-3.4.1"
export HADOOP_CONF_DIR="$HADOOP_HOME/etc/hadoop"
export PATH="$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$PATH"

echo "========== STEP 4: CONFIGURE ENVIRONMENT =========="

if ! grep -q 'HADOOP_HOME=.*hadoop-3.4.1' "$HOME/.bashrc"; then
cat >> "$HOME/.bashrc" <<'EOF'

# Hadoop and Java configuration
export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64
export HADOOP_HOME=$HOME/hadoop-3.4.1
export HADOOP_CONF_DIR=$HADOOP_HOME/etc/hadoop
export PATH=$JAVA_HOME/bin:$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$PATH
EOF
fi

sed -i '/^export JAVA_HOME=/d' "$HADOOP_CONF_DIR/hadoop-env.sh"
echo "export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64" \
  >> "$HADOOP_CONF_DIR/hadoop-env.sh"

echo "========== STEP 5: CONFIGURE HDFS =========="

mkdir -p "$HOME/hadoopdata/hdfs/namenode"
mkdir -p "$HOME/hadoopdata/hdfs/datanode"

cat > "$HADOOP_CONF_DIR/core-site.xml" <<'EOF'
<?xml version="1.0"?>
<configuration>
    <property>
        <name>fs.defaultFS</name>
        <value>hdfs://localhost:9000</value>
    </property>
</configuration>
EOF

cat > "$HADOOP_CONF_DIR/hdfs-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
    <property>
        <name>dfs.replication</name>
        <value>1</value>
    </property>
    <property>
        <name>dfs.namenode.name.dir</name>
        <value>file://$HOME/hadoopdata/hdfs/namenode</value>
    </property>
    <property>
        <name>dfs.datanode.data.dir</name>
        <value>file://$HOME/hadoopdata/hdfs/datanode</value>
    </property>
    <property>
        <name>dfs.namenode.rpc-address</name>
        <value>localhost:9000</value>
    </property>
</configuration>
EOF

echo "========== STEP 6: FORMAT NAMENODE IF REQUIRED =========="

if [ ! -f "$HOME/hadoopdata/hdfs/namenode/current/VERSION" ]; then
    hdfs namenode -format -force
else
    echo "Existing NameNode metadata found. Skipping format."
fi

echo "========== STEP 7: START HDFS =========="

start-dfs.sh

echo "Waiting for HDFS..."
for i in $(seq 1 30); do
    if hdfs dfs -ls / >/dev/null 2>&1; then
        echo "HDFS is responding."
        break
    fi
    sleep 2
done

hdfs dfsadmin -safemode wait

echo "========== STEP 8: CHECK HDFS =========="

hdfs dfs -mkdir -p "/user/$USER/input"
hdfs dfs -mkdir -p "/user/$USER/output"

hdfs dfsadmin -report
hdfs dfs -ls /

echo "========== STEP 9: UPLOAD ORIGINAL DATASET =========="

DATASET="data/raw/ChargePoint Data CY20Q4.csv"

if [ ! -f "$DATASET" ]; then
    echo "ERROR: Dataset not found at $DATASET"
    exit 1
fi

hdfs dfs -put -f "$DATASET" "/user/$USER/input/chargepoint.csv"

echo "Dataset uploaded:"
hdfs dfs -ls "/user/$USER/input"

echo "========== STEP 10: CHECK PYSPARK =========="

if ! python -c "import pyspark; assert pyspark.__version__ == '3.5.7'" 2>/dev/null; then
    uv pip install pyspark==3.5.7
fi

python -c "import pyspark; print('PySpark version:', pyspark.__version__)"

echo "========== SETUP COMPLETED =========="
echo "Hadoop: $HADOOP_HOME"
echo "HDFS: hdfs://localhost:9000"
echo "Dataset: /user/$USER/input/chargepoint.csv"
