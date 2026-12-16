"""ROS 2 single-station recorder; no command publisher."""
import json,sys,time
from pathlib import Path
import cv2
from scipy.spatial.transform import Rotation
from robot07 import transform,pose

def main():
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.time import Time
    from sensor_msgs.msg import Image,CameraInfo
    from tf2_ros import Buffer,TransformListener,TransformException
    from cv_bridge import CvBridge
    config=json.loads(Path(sys.argv[1]).read_text())
    dest=Path(sys.argv[2])
    if dest.exists():raise FileExistsError(dest)
    rclpy.init(args=[])
    node=rclpy.create_node('autobim_station')
    buf=Buffer();listener=TransformListener(buf,node)
    latest={}
    for key,kind in [('image',Image),('info',CameraInfo)]:
        node.create_subscription(kind,config[key],lambda msg,k=key:latest.update({k:msg}),qos_profile_sensor_data)
    def matrix(a,b,stamp):
        tf=buf.lookup_transform(a,b,stamp).transform
        q,t=tf.rotation,tf.translation
        return transform(Rotation.from_quat([q.x,q.y,q.z,q.w]).as_matrix(),[t.x,t.y,t.z])
    try:
        end=time.monotonic()+30
        while time.monotonic()<end:
            rclpy.spin_once(node,timeout_sec=.05)
            if len(latest)<2:continue
            img,info=latest['image'],latest['info']
            stamp=Time.from_msg(img.header.stamp)
            if not stamp.nanoseconds or img.header.frame_id!=info.header.frame_id:continue
            if abs(Time.from_msg(info.header.stamp).nanoseconds-stamp.nanoseconds)>20000000:continue
            if (img.width,img.height)!=(info.width,info.height):continue
            try:
                T=matrix(config['map'],config['base'],stamp)
                E=matrix(config['base'],img.header.frame_id,stamp)
            except TransformException:continue
            row=dict(key=config['key'],image_ns=stamp.nanoseconds,pose_ns=stamp.nanoseconds,
                     K=[list(info.p[i:i+3]) for i in (0,4,8)],size=[img.width,img.height],
                     building_map=config['building_map'],map_base=T,base_optical=E)
            pose(row)
            frame=CvBridge().imgmsg_to_cv2(img,'bgr8')
            dest.mkdir(parents=True)
            if not cv2.imwrite(str(dest/'frame.png'),frame):raise IOError(dest)
            (dest/'frame.json').write_text(json.dumps(row,indent=2))
            return
        raise TimeoutError('check rectified topics, TF and synchronized timestamps')
    finally:
        node.destroy_node();rclpy.shutdown()

if __name__=='__main__':main()
