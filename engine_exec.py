"""POSIX resource limit launcher. Process limits are NOT a security sandbox."""
import os,resource,sys
memory=int(sys.argv[1])*1024*1024
resource.setrlimit(resource.RLIMIT_AS,(memory,memory))
resource.setrlimit(resource.RLIMIT_CPU,(20,22))
resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024*1024,4*1024*1024))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.execvp(sys.argv[2],sys.argv[2:])
