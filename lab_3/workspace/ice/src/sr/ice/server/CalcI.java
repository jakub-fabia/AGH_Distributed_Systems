package sr.ice.server;

import Demo.A;
import Demo.Calc;
import com.zeroc.Ice.Current;

import java.util.Arrays;

public class CalcI implements Calc {
	private static final long serialVersionUID = -2448962912780867770L;
	long counter = 0;

	@Override
	public long add(int a, int b, Current __current) {
		System.out.println("ADD: a = " + a + ", b = " + b + ", result = " + (a + b) + " ServantID: " + __current.id.category + " " + __current.id.name);
		System.out.println("ServantID: " + __current.id.category + " " + __current.id.name);

		if (a > 1000 || b > 1000) {
			try {
				Thread.sleep(6000);
			} catch (InterruptedException ex) {
				Thread.currentThread().interrupt();
			}
		}

		if (__current.ctx.values().size() > 0) {
			System.out.println("There are some properties in the context");
		}

		return a + b;
	}

	@Override
	public long subtract(int a, int b, Current __current) {
		System.out.println("SUBTRACT: a = " + a + ", b = " + b + ", result = " + (a - b));
		System.out.println("ServantID: " + __current.id.category + " " + __current.id.name);
		return a - b;
	}

	@Override
	public /*synchronized*/ void op(A a1, short b1, Current current) {
		System.out.println("OP" + (++counter));
		try {
			Thread.sleep(500);
		} catch (java.lang.InterruptedException ex) {
			Thread.currentThread().interrupt();
		}
	}

	@Override
	public double avg(double[] nums, Current __current) {
		System.out.println("AVERAGE: nums = " + Arrays.toString(nums) + ", result = " + Arrays.stream(nums).average());
		System.out.println("ServantID: " + __current.id.category + " " + __current.id.name);
		return Arrays.stream(nums).average().orElse(0);
	}
}